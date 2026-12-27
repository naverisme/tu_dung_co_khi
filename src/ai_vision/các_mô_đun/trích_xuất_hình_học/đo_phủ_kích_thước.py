"""Estimate object spans from disconnected change pixels in pocket coordinates."""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class PhủKíchThước:
    hộp_hốc: tuple[int, int, int, int]
    hộp_vật: tuple[int, int, int, int] | None
    hộp_phần_trong_hốc: tuple[int, int, int, int] | None
    phủ_ngang: float
    phủ_dọc: float
    phủ_ngang_trong_hốc: float
    phủ_dọc_trong_hốc: float
    tâm_ngang_theo_hốc: float | None
    tâm_dọc_theo_hốc: float | None
    tỷ_lệ_pixel_ngoài_hốc: float
    pixel_vật: int
    chạm_biên_ảnh: bool
    phân_vị_bỏ_mỗi_đuôi: float


@dataclass(frozen=True)
class DungSaiPhủ:
    """Explicit relative tolerances; caller must supply their calibration origin."""

    ngang: float
    dọc: float
    lệch_tâm: float

    def __post_init__(self) -> None:
        if any(not np.isfinite(value) or not 0 <= value < 1
               for value in (self.ngang, self.dọc, self.lệch_tâm)):
            raise ValueError("Tolerances must be finite fractions in [0, 1).")


@dataclass(frozen=True)
class SoSánhPhủ:
    tỷ_lệ_ngang_so_mẫu: float | None
    tỷ_lệ_dọc_so_mẫu: float | None
    lệch_tâm_ngang: float | None
    lệch_tâm_dọc: float | None
    trạng_thái_kích_thước: str
    trạng_thái_vị_trí: str


def _hộp_phân_vị(mask: np.ndarray, tail: float) -> tuple[int, int, int, int] | None:
    """Use marginal pixel mass, preserving holes and all disconnected support."""
    if not np.any(mask):
        return None
    bounds = []
    for axis in (0, 1):
        projection = np.count_nonzero(mask, axis=axis)
        cumulative = np.cumsum(projection)
        low = int(np.searchsorted(cumulative, cumulative[-1] * tail, side="right"))
        high = int(np.searchsorted(cumulative, cumulative[-1] * (1 - tail), side="left"))
        bounds.append((low, high))
    (x0, x1), (y0, y1) = bounds
    return x0, y0, x1 - x0 + 1, y1 - y0 + 1


def đo_phủ_kích_thước(
    mask_vật: np.ndarray,
    mask_hốc: np.ndarray,
    phân_vị_bỏ_mỗi_đuôi: float = 0.005,
) -> PhủKíchThước:
    """Report full and in-pocket spans; never clip the object before size measurement.

    The default span retains the central 99% of changed-pixel mass per axis.
    This is a segmentation statistic, not a millimetre measurement. Axes are
    those of the rectified tray; rotation still affects apparent spans.
    """
    if not np.isfinite(phân_vị_bỏ_mỗi_đuôi) or not 0 <= phân_vị_bỏ_mỗi_đuôi < 0.5:
        raise ValueError("Tail fraction must be finite and in [0, 0.5).")
    if any(not isinstance(mask, np.ndarray) or mask.ndim != 2 or mask.dtype != np.uint8
           for mask in (mask_vật, mask_hốc)):
        raise ValueError("Masks must be single-channel uint8 arrays.")
    if mask_vật.shape != mask_hốc.shape or not np.any(mask_hốc):
        raise ValueError("Masks must match and the pocket must be nonempty.")
    pocket_box = cv2.boundingRect(mask_hốc)
    px, py, pw, ph = pocket_box
    # Measure all object pixels, including those outside the pocket. Translate
    # crop-local quantiles back to the frame; no object clipping or resizing.
    ox, oy, ow, oh = cv2.boundingRect(mask_vật)
    window = (slice(oy, oy + oh), slice(ox, ox + ow))
    core = mask_vật[window] > 0
    pocket = mask_hốc[window] > 0

    def frame_box(mask):
        box = _hộp_phân_vị(mask, phân_vị_bỏ_mỗi_đuôi)
        return (box[0] + ox, box[1] + oy, box[2], box[3]) if box else None

    full_box = frame_box(core)
    inside_box = frame_box(core & pocket)
    total = int(np.count_nonzero(core))
    edge = bool(total and (ox == 0 or oy == 0 or ox + ow == mask_vật.shape[1] or oy + oh == mask_vật.shape[0]))
    return PhủKíchThước(
        pocket_box, full_box, inside_box,
        full_box[2] / pw if full_box else 0.0,
        full_box[3] / ph if full_box else 0.0,
        inside_box[2] / pw if inside_box else 0.0,
        inside_box[3] / ph if inside_box else 0.0,
        ((full_box[0] + (full_box[2] - 1) / 2) - px) / pw if full_box else None,
        ((full_box[1] + (full_box[3] - 1) / 2) - py) / ph if full_box else None,
        float(np.count_nonzero(core & ~pocket) / total) if total else 0.0,
        total, edge, phân_vị_bỏ_mỗi_đuôi,
    )


def so_sánh_phủ_kích_thước(
    mẫu: PhủKíchThước,
    hiện_tại: PhủKíchThước,
    dung_sai: DungSaiPhủ | None = None,
) -> SoSánhPhủ:
    """Compare pocket-relative spans for the same tool and compatible pocket type."""
    if mẫu.phân_vị_bỏ_mỗi_đuôi != hiện_tại.phân_vị_bỏ_mỗi_đuôi:
        raise ValueError("Reference and inspection must use the same span estimator.")
    if not mẫu.pixel_vật or mẫu.chạm_biên_ảnh:
        raise ValueError("Reference must contain an object and cannot touch the frame edge.")
    if not hiện_tại.pixel_vật:
        return SoSánhPhủ(None, None, None, None, "KHONG_CO_UNG_VIEN", "KHONG_CO_UNG_VIEN")
    width_ratio = hiện_tại.phủ_ngang / mẫu.phủ_ngang
    height_ratio = hiện_tại.phủ_dọc / mẫu.phủ_dọc
    dx = hiện_tại.tâm_ngang_theo_hốc - mẫu.tâm_ngang_theo_hốc
    dy = hiện_tại.tâm_dọc_theo_hốc - mẫu.tâm_dọc_theo_hốc
    if hiện_tại.chạm_biên_ảnh:
        size_state = position_state = "CAN_XAC_NHAN_BIEN_ANH"
    elif dung_sai is None:
        size_state = position_state = "CHUA_CO_DUNG_SAI"
    else:
        size_ok = abs(width_ratio - 1) <= dung_sai.ngang + 1e-9 and abs(height_ratio - 1) <= dung_sai.dọc + 1e-9
        position_ok = abs(dx) <= dung_sai.lệch_tâm + 1e-9 and abs(dy) <= dung_sai.lệch_tâm + 1e-9
        size_state = "DAT_DO_PHU" if size_ok else "NGOAI_DUNG_SAI_DO_PHU"
        position_state = "TRONG_DUNG_SAI_TAM" if position_ok else "LECH_TAM"
    return SoSánhPhủ(width_ratio, height_ratio, dx, dy, size_state, position_state)
