"""Compare disconnected support without contour filling or scale normalization."""

import numpy as np


def so_sánh_phân_bố(reference: np.ndarray, current: np.ndarray,
                   cached_reference: dict | None = None, chi_tiết: bool = True) -> dict:
    if reference.shape != current.shape or not np.any(reference) or not np.any(current):
        raise ValueError("Nonempty same-sized masks required for pixel profiles.")
    result = {"method": "CENTROID_ALIGNED_PROJECTIONS_NO_SCALING", "axes": {}}
    distances = []
    for name, axis in (("columns", 0), ("rows", 1)):
        a = (cached_reference[name] if cached_reference is not None
             else np.count_nonzero(reference, axis=axis).astype(float))
        b = np.count_nonzero(current, axis=axis).astype(float)
        positions = np.arange(len(a))
        shift = float(np.dot(positions, a) / a.sum() - np.dot(positions, b) / b.sum())
        # Shift onto an expanded canvas so out-of-frame samples cannot wrap or disappear.
        grid = np.arange(-len(a), 2 * len(a), dtype=float)
        pa = np.interp(grid, positions, a / a.sum(), left=0, right=0)
        pb = np.interp(grid - shift, positions, b / b.sum(), left=0, right=0)
        distance = float(0.5 * np.abs(pa - pb).sum())
        distances.append(distance)
        result["axes"][name] = {"translation_for_shape_only_px": shift,
                                  "distribution_distance": distance}
        if chi_tiết:
            result["axes"][name].update({"reference_counts": a.astype(int).tolist(),
                                        "current_counts": b.astype(int).tolist()})
    result["maximum_distance"] = max(distances)
    return result
