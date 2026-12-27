"""Freeze a background-noise threshold map during setup; never rescale per frame."""

from dataclasses import dataclass
from typing import Sequence

import cv2
import numpy as np

from .bù_ánh_sáng import bù_ánh_sáng


@dataclass(frozen=True)
class MẫuNềnCốĐịnh:
    ảnh_nền: np.ndarray
    ngưỡng: np.ndarray
    mask_ổn_định: np.ndarray
    số_ảnh_trống: int


@dataclass(frozen=True)
class ChênhLệchCốĐịnh:
    delta: np.ndarray
    mask: np.ndarray
    dịch_lab: tuple[float, float, float]
    lab_đã_bù: np.ndarray
    bù_sáng: dict


def _lab(frame: np.ndarray) -> np.ndarray:
    if not isinstance(frame, np.ndarray) or frame.dtype != np.uint8 or frame.ndim != 3 or frame.shape[2] != 3:
        raise ValueError("Expected a uint8 BGR frame.")
    return cv2.cvtColor(frame, cv2.COLOR_BGR2LAB).astype(np.float32)


def tạo_mẫu_nền_cố_định(
    ảnh_trống_đã_căn: Sequence[np.ndarray], mask_ổn_định: np.ndarray,
    ngưỡng_sàn: float, hệ_số_nhiễu: float = 3.0,
    chính_sách_sáng: dict | None = None,
) -> MẫuNềnCốĐịnh:
    """Aligned empty frames only. A single frame records zero measured repeatability."""
    if not ảnh_trống_đã_căn or not np.isfinite(ngưỡng_sàn) or ngưỡng_sàn <= 0:
        raise ValueError("Empty setup frames and a positive Lab8 threshold floor are required.")
    if not np.isfinite(hệ_số_nhiễu) or hệ_số_nhiễu < 0:
        raise ValueError("Noise multiplier must be finite and nonnegative.")
    shape = ảnh_trống_đã_căn[0].shape
    labs = [_lab(frame) for frame in ảnh_trống_đã_căn]
    if any(frame.shape != shape for frame in ảnh_trống_đã_căn):
        raise ValueError("Empty frames must be registered to the same geometry.")
    if mask_ổn_định.shape != shape[:2] or mask_ổn_định.dtype != np.uint8 or not np.any(mask_ổn_định):
        raise ValueError("A matching nonempty stable-background mask is required.")
    baseline = np.median(np.stack(ảnh_trống_đã_căn), axis=0).astype(np.uint8)
    base_lab = _lab(baseline)
    errors = []
    for lab in labs:
        corrected, fit = bù_ánh_sáng(base_lab, lab, mask_ổn_định > 0, chính_sách_sáng)
        if fit["reasons"]:
            raise ValueError(f"Empty setup illumination rejected: {fit['reasons']}")
        errors.append(np.linalg.norm(base_lab - corrected, axis=2))
    errors = np.stack(errors)
    median = np.median(errors, axis=0)
    mad = np.median(np.abs(errors - median), axis=0)
    threshold = np.maximum(ngưỡng_sàn, median + hệ_số_nhiễu * 1.4826 * mad).astype(np.float32)
    return MẫuNềnCốĐịnh(baseline, threshold, mask_ổn_định.copy(), len(labs))


def tách_theo_nền_cố_định(
    mẫu: MẫuNềnCốĐịnh, ảnh: np.ndarray, mask_hợp_lệ: np.ndarray | None = None,
    chính_sách_sáng: dict | None = None,
    lab_nền: np.ndarray | None = None,
) -> ChênhLệchCốĐịnh:
    base, current = (_lab(mẫu.ảnh_nền) if lab_nền is None else lab_nền), _lab(ảnh)
    if base.shape != current.shape:
        raise ValueError("Inspection must match setup geometry.")
    valid = np.ones(base.shape[:2], dtype=bool) if mask_hợp_lệ is None else mask_hợp_lệ > 0
    if valid.shape != base.shape[:2]:
        raise ValueError("Valid mask must match setup geometry.")
    stable = (mẫu.mask_ổn_định > 0) & valid
    if not np.any(stable):
        raise ValueError("No valid background remains for illumination correction.")
    corrected, fit = bù_ánh_sáng(base, current, stable, chính_sách_sáng)
    delta = np.linalg.norm(base - corrected, axis=2)
    mask = np.where((delta > mẫu.ngưỡng) & valid, 255, 0).astype(np.uint8)
    return ChênhLệchCốĐịnh(delta, mask, tuple(fit["shift_lab"]), corrected, fit)
