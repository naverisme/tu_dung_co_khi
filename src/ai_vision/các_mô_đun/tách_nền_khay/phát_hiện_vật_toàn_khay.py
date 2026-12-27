"""Find changed-object candidates before associating them with any pocket."""

from dataclasses import dataclass
from typing import Mapping

import cv2
import numpy as np

from .tạo_bao_vùng_vật import BộTạoBaoVùngVật


@dataclass(frozen=True)
class ChínhSáchỨngViênVật:
    grouping_ratio: float = 0.014
    minimum_dense_to_pocket_ratio: float = 0.01
    minimum_overlap_ratio: float = 0.02


@dataclass(frozen=True)
class ỨngViênVật:
    id_vật: str
    mask_lõi: np.ndarray
    mask_bao: np.ndarray
    id_hốc: str | None
    tỷ_lệ_trong_hốc: float
    tỷ_lệ_giao_hốc: dict[str, float]
    bbox_xywh: tuple[int, int, int, int]
    pixel_lõi: int
    pixel_bao: int


@dataclass(frozen=True)
class KếtQuảVậtToànKhay:
    các_vật: tuple[ỨngViênVật, ...]
    mask_bao_toàn_khay: np.ndarray
    mask_thay_đổi_nhỏ: np.ndarray
    ngưỡng_pixel_lõi: int


class BộPhátHiệnVậtToànKhay:
    """Group dense changes globally; pocket masks are used only for association."""

    def __init__(self, chính_sách: ChínhSáchỨngViênVật = ChínhSáchỨngViênVật()):
        if not 0 < chính_sách.grouping_ratio < 1:
            raise ValueError("grouping_ratio must be between zero and one.")
        if not 0 < chính_sách.minimum_dense_to_pocket_ratio < 1:
            raise ValueError("minimum_dense_to_pocket_ratio must be between zero and one.")
        if not 0 <= chính_sách.minimum_overlap_ratio <= 1:
            raise ValueError("minimum_overlap_ratio must be between zero and one.")
        self.chính_sách = chính_sách

    def phát_hiện(self, mask_dày: np.ndarray, masks_hốc: Mapping[str, np.ndarray]) -> KếtQuảVậtToànKhay:
        if not isinstance(mask_dày, np.ndarray) or mask_dày.ndim != 2 or mask_dày.dtype != np.uint8:
            raise ValueError("mask_dày must be a single-channel uint8 image.")
        if not masks_hốc:
            raise ValueError("At least one pocket mask is required.")
        for pocket_id, mask in masks_hốc.items():
            if not pocket_id or not isinstance(mask, np.ndarray) or mask.shape != mask_dày.shape or mask.ndim != 2 or not np.any(mask):
                raise ValueError("Every pocket mask must match the change mask and be nonempty.")

        pocket_areas = [int(np.count_nonzero(mask)) for mask in masks_hốc.values()]
        minimum_pixels = max(1, int(round(float(np.median(pocket_areas)) * self.chính_sách.minimum_dense_to_pocket_ratio)))
        side = max(3, int(round(max(mask_dày.shape) * self.chính_sách.grouping_ratio)) | 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (side, side))
        grouped = cv2.dilate(mask_dày, kernel)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(grouped)
        envelope_builder = BộTạoBaoVùngVật()
        envelope_all = np.zeros_like(mask_dày)
        small_changes = np.zeros_like(mask_dày)
        candidates = []

        for index in range(1, count):
            x, y, width, height, _ = (int(value) for value in stats[index])
            component = np.zeros_like(mask_dày)
            region = component[y:y + height, x:x + width]
            region[(labels[y:y + height, x:x + width] == index) & (mask_dày[y:y + height, x:x + width] > 0)] = 255
            dense_pixels = int(np.count_nonzero(region))
            if dense_pixels < minimum_pixels:
                small_changes = cv2.bitwise_or(small_changes, component)
                continue

            envelope = envelope_builder.tạo(component)
            envelope_all = cv2.bitwise_or(envelope_all, envelope)
            envelope_pixels = int(np.count_nonzero(envelope))
            contours, _ = cv2.findContours(envelope, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            ex, ey, ew, eh = cv2.boundingRect(np.vstack(contours))
            window = (slice(ey, ey + eh), slice(ex, ex + ew))
            overlaps = {
                pocket_id: int(np.count_nonzero(cv2.bitwise_and(envelope[window], pocket_mask[window]))) / envelope_pixels
                for pocket_id, pocket_mask in masks_hốc.items()
            }
            best_id = max(overlaps, key=overlaps.get)
            assigned_id = best_id if overlaps[best_id] >= self.chính_sách.minimum_overlap_ratio else None
            candidates.append(ỨngViênVật(
                id_vật=f"vật_{len(candidates) + 1:03d}",
                mask_lõi=component,
                mask_bao=envelope,
                id_hốc=assigned_id,
                tỷ_lệ_trong_hốc=overlaps[best_id] if assigned_id else 0.0,
                tỷ_lệ_giao_hốc=overlaps,
                bbox_xywh=(ex, ey, ew, eh),
                pixel_lõi=dense_pixels,
                pixel_bao=envelope_pixels,
            ))

        return KếtQuảVậtToànKhay(tuple(candidates), envelope_all, small_changes, minimum_pixels)
