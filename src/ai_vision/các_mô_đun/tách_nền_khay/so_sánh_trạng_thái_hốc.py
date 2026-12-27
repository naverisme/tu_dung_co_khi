"""VIS-12: compare an inspection frame against the empty-tray baseline per pocket."""

from dataclasses import dataclass
from enum import Enum
from typing import Mapping, Tuple

import cv2
import numpy as np

from .căn_chỉnh_nền import BộCănChỉnhNền
from .chênh_lệch_lab import BộTạoChênhLệchLab
from .lọc_nhiễu_mật_độ import BộLọcNhiễuMậtĐộ


class TrạngTháiHốc(str, Enum):
    TRỐNG = "TRONG"
    CÓ_VẬT_CẦN_KIỂM = "CO_VAT_CAN_KIEM"
    CẦN_XÁC_NHẬN = "CAN_XAC_NHAN"


@dataclass(frozen=True)
class ChínhSáchSoSánhHốc:
    empty_ratio_max: float = 0.01
    occupied_ratio_min: float = 0.03
    density_window_ratio: float = 0.012
    density_minimum: float = 0.15


@dataclass(frozen=True)
class KếtQuảMộtHốc:
    id_hốc: str
    trạng_thái: TrạngTháiHốc
    tỷ_lệ_thay_đổi: float
    pixel_thay_đổi: int
    pixel_hốc: int


@dataclass(frozen=True)
class KếtQuảSoSánhHốc:
    ecc_correlation: float
    delta_u8: np.ndarray
    mask_thay_đổi: np.ndarray
    các_hốc: Tuple[KếtQuảMộtHốc, ...]


class BộSoSánhTrạngTháiHốc:
    """Classify each registered pocket without relying on tray coordinates.

    A pocket is only marked empty when its dense change coverage is very low.
    The intermediate state protects small changes from being silently discarded.
    """

    def __init__(self, chính_sách: ChínhSáchSoSánhHốc = ChínhSáchSoSánhHốc()):
        if not 0 <= chính_sách.empty_ratio_max < chính_sách.occupied_ratio_min <= 1:
            raise ValueError("Pocket coverage thresholds must satisfy 0 <= empty < occupied <= 1.")
        self.chính_sách = chính_sách

    def so_sánh(
        self,
        baseline_bgr: np.ndarray,
        inspection_bgr: np.ndarray,
        masks_hốc: Mapping[str, np.ndarray],
    ) -> KếtQuảSoSánhHốc:
        self._validate(baseline_bgr, inspection_bgr, masks_hốc)
        height, width = baseline_bgr.shape[:2]
        combined_pocket_mask = np.zeros((height, width), dtype=np.uint8)
        for mask in masks_hốc.values():
            combined_pocket_mask = cv2.bitwise_or(combined_pocket_mask, mask)
        exclusion_side = max(3, int(round(min(height, width) * 0.02)) | 1)
        exclusion_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (exclusion_side, exclusion_side))
        stable_background = cv2.bitwise_not(cv2.dilate(combined_pocket_mask, exclusion_kernel))
        alignment = BộCănChỉnhNền().căn_chỉnh(baseline_bgr, inspection_bgr, stable_background)
        delta = BộTạoChênhLệchLab().tạo(baseline_bgr, alignment.ảnh_đã_căn_chỉnh, combined_pocket_mask)
        dense_change = BộLọcNhiễuMậtĐộ(
            self.chính_sách.density_window_ratio,
            self.chính_sách.density_minimum,
        ).lọc(delta.mask_thô)

        results = self.phân_loại(dense_change, masks_hốc)
        return KếtQuảSoSánhHốc(alignment.tương_quan_ecc, delta.delta_u8, dense_change, results)

    def phân_loại(
        self,
        mask_thay_đổi: np.ndarray,
        masks_hốc: Mapping[str, np.ndarray],
    ) -> Tuple[KếtQuảMộtHốc, ...]:
        """Phân loại từ mask đã lọc để pipeline không phải tính delta hai lần."""
        if not isinstance(mask_thay_đổi, np.ndarray) or mask_thay_đổi.ndim != 2 or not masks_hốc:
            raise ValueError("A single-channel change mask and pocket masks are required.")
        results = []
        for pocket_id, mask in masks_hốc.items():
            if not isinstance(mask, np.ndarray) or mask.shape != mask_thay_đổi.shape or not np.any(mask):
                raise ValueError("Every pocket mask must be non-empty and match the change mask.")
            pocket_pixels = int(np.count_nonzero(mask))
            changed_pixels = int(np.count_nonzero(cv2.bitwise_and(mask_thay_đổi, mask)))
            ratio = changed_pixels / max(1, pocket_pixels)
            if ratio <= self.chính_sách.empty_ratio_max:
                status = TrạngTháiHốc.TRỐNG
            elif ratio >= self.chính_sách.occupied_ratio_min:
                status = TrạngTháiHốc.CÓ_VẬT_CẦN_KIỂM
            else:
                status = TrạngTháiHốc.CẦN_XÁC_NHẬN
            results.append(KếtQuảMộtHốc(pocket_id, status, round(ratio, 5), changed_pixels, pocket_pixels))
        return tuple(results)

    @staticmethod
    def _validate(baseline: np.ndarray, inspection: np.ndarray, masks: Mapping[str, np.ndarray]) -> None:
        if (
            not isinstance(baseline, np.ndarray)
            or not isinstance(inspection, np.ndarray)
            or baseline.dtype != np.uint8
            or inspection.dtype != np.uint8
            or baseline.ndim != 3
            or baseline.shape[2] != 3
            or baseline.shape != inspection.shape
            or not masks
        ):
            raise ValueError("Frames must be same-sized uint8 BGR images and masks_hốc must not be empty.")
        for pocket_id, mask in masks.items():
            if not pocket_id or not isinstance(mask, np.ndarray) or mask.shape != baseline.shape[:2] or mask.ndim != 2:
                raise ValueError("Every pocket mask must be a same-sized, single-channel image.")
