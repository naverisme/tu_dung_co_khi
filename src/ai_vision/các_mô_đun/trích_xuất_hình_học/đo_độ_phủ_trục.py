"""Measure row/column projections of undilated changed pixels."""

from dataclasses import dataclass
from typing import Mapping

import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_nền_khay import KếtQuảVậtToànKhay


@dataclass(frozen=True)
class ĐộPhủTheoTrục:
    id_vật: str
    id_hốc: str | None
    vùng_xem_xywh: tuple[int, int, int, int]
    hộp_hốc_xywh: tuple[int, int, int, int] | None
    pixel_theo_hàng: np.ndarray
    pixel_theo_cột: np.ndarray
    pixel_hốc_theo_hàng: np.ndarray
    pixel_hốc_theo_cột: np.ndarray
    số_hàng_có_thay_đổi: int
    số_cột_có_thay_đổi: int
    tâm_pixel_xy: tuple[float, float]


class BộĐoĐộPhủTrục:
    """Project every changed core pixel; holes need not be filled or joined."""

    def __init__(self, tỷ_lệ_lề: float = 0.10):
        if not 0 <= tỷ_lệ_lề < 1:
            raise ValueError("Margin ratio must be between zero and one.")
        self.tỷ_lệ_lề = tỷ_lệ_lề

    def đo(self, vật_toàn_khay: KếtQuảVậtToànKhay, masks_hốc: Mapping[str, np.ndarray]) -> tuple[ĐộPhủTheoTrục, ...]:
        if not isinstance(vật_toàn_khay, KếtQuảVậtToànKhay) or not masks_hốc:
            raise ValueError("Candidates and pocket masks are required.")
        height, width = vật_toàn_khay.mask_bao_toàn_khay.shape
        for pocket_id, mask in masks_hốc.items():
            if not pocket_id or not isinstance(mask, np.ndarray) or mask.shape != (height, width) or mask.ndim != 2:
                raise ValueError("Pocket masks must match the rectified image.")
        results = []
        for candidate in vật_toàn_khay.các_vật:
            if candidate.mask_lõi.shape != (height, width) or not np.any(candidate.mask_lõi):
                raise ValueError("Candidate core must be nonempty and match the rectified image.")
            if candidate.id_hốc is not None and candidate.id_hốc not in masks_hốc:
                raise ValueError("Candidate refers to an unknown pocket.")
            pocket = masks_hốc[candidate.id_hốc] if candidate.id_hốc is not None else np.zeros((height, width), np.uint8)
            pocket_box = cv2.boundingRect(cv2.findNonZero(pocket)) if candidate.id_hốc is not None else None
            candidate_box = cv2.boundingRect(cv2.findNonZero(candidate.mask_lõi))
            anchor = pocket_box or candidate_box
            margin = int(round(max(anchor[2], anchor[3]) * self.tỷ_lệ_lề))
            x0 = max(0, min(anchor[0], candidate_box[0]) - margin)
            y0 = max(0, min(anchor[1], candidate_box[1]) - margin)
            x1 = min(width, max(anchor[0] + anchor[2], candidate_box[0] + candidate_box[2]) + margin)
            y1 = min(height, max(anchor[1] + anchor[3], candidate_box[1] + candidate_box[3]) + margin)
            core_crop = candidate.mask_lõi[y0:y1, x0:x1] > 0
            pocket_crop = pocket[y0:y1, x0:x1] > 0
            ys, xs = np.nonzero(candidate.mask_lõi)
            results.append(ĐộPhủTheoTrục(
                id_vật=candidate.id_vật,
                id_hốc=candidate.id_hốc,
                vùng_xem_xywh=(x0, y0, x1 - x0, y1 - y0),
                hộp_hốc_xywh=pocket_box,
                pixel_theo_hàng=np.count_nonzero(core_crop, axis=1).astype(np.int32),
                pixel_theo_cột=np.count_nonzero(core_crop, axis=0).astype(np.int32),
                pixel_hốc_theo_hàng=np.count_nonzero(pocket_crop, axis=1).astype(np.int32),
                pixel_hốc_theo_cột=np.count_nonzero(pocket_crop, axis=0).astype(np.int32),
                số_hàng_có_thay_đổi=int(np.count_nonzero(np.any(core_crop, axis=1))),
                số_cột_có_thay_đổi=int(np.count_nonzero(np.any(core_crop, axis=0))),
                tâm_pixel_xy=(float(np.mean(xs)), float(np.mean(ys))),
            ))
        return tuple(results)
