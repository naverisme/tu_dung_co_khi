"""Local evidence gates: inspect surrounding background without normalizing objects."""

import cv2
import numpy as np

from ..tách_nền_khay.chênh_lệch_cố_định import ChênhLệchCốĐịnh, MẫuNềnCốĐịnh
from .căn_chỉnh_cục_bộ import đo_căn_chỉnh_cục_bộ
from src.ai_vision.preprocessing.vùng_ảnh import lát_cắt_vùng


def _vành_quanh_hốc(mask: np.ndarray, kernel: np.ndarray, radius: int) -> np.ndarray:
    """Dilate only where the pocket can influence the result; keep full-frame coordinates."""
    x, y, width, height = cv2.boundingRect(mask)
    x0, y0 = max(0, x - radius), max(0, y - radius)
    x1 = min(mask.shape[1], x + width + radius)
    y1 = min(mask.shape[0], y + height + radius)
    expanded = np.zeros_like(mask)
    patch = np.uint8(mask[y0:y1, x0:x1] > 0) * 255
    if kernel.shape[0] > 31:
        # Large elliptical morphology is costly. OpenCV's frequency-domain
        # filter is equivalent for binary masks after rejecting DFT roundoff.
        overlap = cv2.filter2D(patch, -1, kernel, borderType=cv2.BORDER_CONSTANT)
        expanded[y0:y1, x0:x1] = np.uint8(overlap >= 128) * 255
    else:
        expanded[y0:y1, x0:x1] = cv2.dilate(patch, kernel)
    return expanded


def kiểm_tra_ánh_sáng_hốc(nền: MẫuNềnCốĐịnh, ảnh: np.ndarray,
                         delta: ChênhLệchCốĐịnh, valid: np.ndarray,
                         pockets: dict, policy: dict | None,
                         tài_nguyên=None) -> dict:
    if policy is None:
        return {}
    base_lab = (tài_nguyên.lab_nền if tài_nguyên is not None else
                cv2.cvtColor(nền.ảnh_nền, cv2.COLOR_BGR2LAB))
    blurred_base = (tài_nguyên.blurred_gray_nền if tài_nguyên is not None else
                    cv2.GaussianBlur(cv2.cvtColor(nền.ảnh_nền, cv2.COLOR_BGR2GRAY), (5, 5), 0))
    blurred_grays = (blurred_base,
                    cv2.GaussianBlur(cv2.cvtColor(ảnh, cv2.COLOR_BGR2GRAY), (5, 5), 0))
    radius = max(1, round(min(valid.shape) * policy["ring_width_fraction"]))
    side = max(3, radius * 2 + 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (side, side))
    results = {}
    for key, mask in pockets.items():
        # Halo includes every NCC shift, preserving global-border support exactly.
        windows = getattr(tài_nguyên, "local_windows", None)
        window = lát_cắt_vùng(windows[key]) if windows else (slice(None), slice(None))
        expanded = (tài_nguyên.local_rings[key] if tài_nguyên is not None and tài_nguyên.local_rings
                    else _vành_quanh_hốc(mask, kernel, radius))
        stable = (nền.mask_ổn_định[window] > 0) & (valid[window] > 0)
        local_mask, local_image = mask[window], ảnh[window]
        ring = (expanded > 0) & stable
        inside = (local_mask > 0) & (valid[window] > 0)
        count = int(np.count_nonzero(ring))
        reasons = []
        warnings = []
        metrics = {"background_support_pixels": count}
        if count < policy["minimum_ring_pixels"]:
            reasons.append("INSUFFICIENT_LOCAL_BACKGROUND")
        else:
            alignment = đo_căn_chỉnh_cục_bộ(nền.ảnh_nền[window], local_image, ring, local_mask, policy,
                tuple(gray[window] for gray in blurred_grays))
            metrics["local_alignment"] = alignment
            local_delta = delta.delta[window][ring]
            residual = base_lab[window][ring] - delta.lab_đã_bù[window][ring]
            bad = local_delta > policy["local_delta_limit"]
            fraction = float(np.mean(bad))
            local_p90 = float(np.percentile(local_delta, 90))
            metrics.update({"background_delta_p90": local_p90,
                            "light_delta_p90": float(np.percentile(np.abs(residual[:, 0]), 90)),
                            "chroma_delta_p90": float(np.percentile(np.linalg.norm(residual[:, 1:], axis=1), 90)),
                            "background_bad_fraction": fraction})
            if fraction > policy["maximum_local_bad_fraction"]:
                # Residual can also mean geometry/occlusion; do not claim a shadow identity.
                reasons.append("LOCAL_BACKGROUND_INCONSISTENT")
            if (alignment["reasons"] and fraction <= policy["maximum_local_bad_fraction"]
                    and local_p90 <= policy["local_delta_limit"]):
                # Textureless rings cannot establish a precise local shift. A
                # coherent photometric ring is weaker evidence, not a defect.
                warnings.extend(alignment["reasons"])
            else:
                reasons.extend(alignment["reasons"])
        if not np.any(inside):
            reasons.append("NO_VALID_POCKET_PIXELS")
        else:
            white = float(np.mean(np.all(local_image[inside] >= 250, axis=1)))
            black = float(np.mean(np.all(local_image[inside] <= 5, axis=1)))
            metrics.update({"white_clipped_fraction": white, "black_clipped_fraction": black})
            if white > policy["maximum_white_fraction"]:
                reasons.append("POCKET_OVEREXPOSED")
            if black > policy["maximum_black_fraction"]:
                reasons.append("POCKET_UNDEREXPOSED")
        results[key] = {"đạt": not reasons, "lý_do": reasons, "cảnh_báo": warnings, "số_đo": metrics}
    return results
