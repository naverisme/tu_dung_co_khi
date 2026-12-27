"""Measure changed core pixels against the registered pocket, without dilation."""

from dataclasses import dataclass
from typing import Mapping

import cv2
import numpy as np

from .phát_hiện_vật_toàn_khay import KếtQuảVậtToànKhay


@dataclass(frozen=True)
class SốĐoPixelVật:
    id_vật: str
    id_hốc: str | None
    pixel_thay_đổi: int
    pixel_trong_hốc: int
    pixel_ngoài_hốc: int
    tỷ_lệ_trong_hốc: float


@dataclass(frozen=True)
class KếtQuảĐoPixel:
    các_vật: tuple[SốĐoPixelVật, ...]
    mask_pixel_trong_hốc: np.ndarray
    mask_pixel_ngoài_hốc: np.ndarray


class BộĐoPixelThayĐổi:
    """Use each candidate's undilated dense-change core for all counts."""

    def đo(self, vật_toàn_khay: KếtQuảVậtToànKhay, masks_hốc: Mapping[str, np.ndarray]) -> KếtQuảĐoPixel:
        if not isinstance(vật_toàn_khay, KếtQuảVậtToànKhay) or not masks_hốc:
            raise ValueError("Global candidates and pocket masks are required.")
        shape = vật_toàn_khay.mask_bao_toàn_khay.shape
        for pocket_id, mask in masks_hốc.items():
            if not pocket_id or not isinstance(mask, np.ndarray) or mask.ndim != 2 or mask.shape != shape:
                raise ValueError("Every pocket mask must match the candidate masks.")
        inside_all = np.zeros(shape, dtype=np.uint8)
        outside_all = np.zeros(shape, dtype=np.uint8)
        measured = []
        for candidate in vật_toàn_khay.các_vật:
            core = candidate.mask_lõi
            if core.shape != shape or core.ndim != 2:
                raise ValueError("Candidate core mask must match the pocket masks.")
            if candidate.id_hốc is not None and candidate.id_hốc not in masks_hốc:
                raise ValueError("Candidate refers to an unknown pocket.")
            inside = (cv2.bitwise_and(core, masks_hốc[candidate.id_hốc])
                      if candidate.id_hốc is not None else np.zeros_like(core))
            outside = cv2.bitwise_and(core, cv2.bitwise_not(inside))
            inside_all = cv2.bitwise_or(inside_all, inside)
            outside_all = cv2.bitwise_or(outside_all, outside)
            total = int(np.count_nonzero(core))
            inside_pixels = int(np.count_nonzero(inside))
            outside_pixels = int(np.count_nonzero(outside))
            measured.append(SốĐoPixelVật(
                candidate.id_vật, candidate.id_hốc, total, inside_pixels,
                outside_pixels, inside_pixels / total if total else 0.0,
            ))
        return KếtQuảĐoPixel(tuple(measured), inside_all, outside_all)
