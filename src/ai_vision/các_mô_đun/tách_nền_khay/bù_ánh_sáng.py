"""Bounded photometric fitting on registered background, never on object ROIs."""

import numpy as np


def bù_ánh_sáng(base: np.ndarray, current: np.ndarray, stable: np.ndarray,
                 policy: dict | None = None) -> tuple[np.ndarray, dict]:
    """Fit Lab8 L gain/offset and chroma offsets; keep raw failures visible."""
    # Gather before subtracting: no full-frame 3-channel temporary just for a median.
    # Explicit signed floating subtraction also supports compact uint8 Lab caches.
    dtype = np.result_type(base.dtype, current.dtype, np.float32)
    shift = np.median(np.subtract(base[stable], current[stable], dtype=dtype), axis=0)
    if policy is None:
        return np.clip(current + shift, 0, 255), {
            "method": "LEGACY_LAB_SHIFT", "shift_lab": shift.tolist(), "reasons": []}
    support = stable & (base[..., 0] > 5) & (base[..., 0] < 250)
    support &= (current[..., 0] > 5) & (current[..., 0] < 250)
    fraction = float(np.count_nonzero(support) / max(1, np.count_nonzero(stable)))
    x = current[..., 0][support].astype(np.float64)
    y = base[..., 0][support].astype(np.float64)
    stride = max(1, int(np.ceil(len(x) / 20000)))
    x, y = x[::stride], y[::stride]
    reasons = []
    gain, offset = 1.0, float(shift[0])
    if len(x) < 100 or fraction < policy["minimum_fit_support"]:
        reasons.append("INSUFFICIENT_PHOTOMETRIC_SUPPORT")
    elif float(np.percentile(x, 90) - np.percentile(x, 10)) < policy["minimum_l_range"]:
        reasons.append("INSUFFICIENT_PHOTOMETRIC_RANGE")
    else:
        # Iteratively reweighted least squares reduces influence of changed background.
        for _ in range(6):
            residual = y - (gain * x + offset)
            scale = max(1.0, 1.4826 * float(np.median(np.abs(residual - np.median(residual)))))
            weights = np.minimum(1.0, 1.5 * scale / np.maximum(np.abs(residual), 1e-6))
            mean_x, mean_y = np.average(x, weights=weights), np.average(y, weights=weights)
            variance = np.sum(weights * (x - mean_x) ** 2)
            gain = float(np.sum(weights * (x - mean_x) * (y - mean_y)) / max(variance, 1e-9))
            offset = float(mean_y - gain * mean_x)
    if not policy["minimum_gain"] <= gain <= policy["maximum_gain"]:
        reasons.append("EXCESSIVE_PHOTOMETRIC_GAIN")
    if abs(offset) > policy["maximum_l_offset"]:
        reasons.append("EXCESSIVE_PHOTOMETRIC_OFFSET")
    chroma = (np.median(np.subtract(base[..., 1:][support], current[..., 1:][support], dtype=dtype), axis=0)
              if np.any(support) else shift[1:])
    if float(np.max(np.abs(chroma))) > policy["maximum_chroma_shift"]:
        reasons.append("EXCESSIVE_CHROMA_SHIFT")
    corrected = current.copy()
    corrected[..., 0] = gain * current[..., 0] + offset
    corrected[..., 1:] += chroma
    corrected = np.clip(corrected, 0, 255)
    return corrected, {"method": "ROBUST_L_AFFINE_AB_SHIFT", "gain_l": gain,
                       "offset_l": offset, "shift_ab": chroma.tolist(),
                       "shift_lab": shift.tolist(), "fit_support_fraction": fraction,
                       "fit_sample_count": len(x), "reasons": reasons}
