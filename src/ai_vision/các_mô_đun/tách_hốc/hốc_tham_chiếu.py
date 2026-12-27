"""Extract a complete visible empty cavity as a reusable test reference."""

from dataclasses import dataclass
from typing import Optional, Tuple

import cv2
import numpy as np


@dataclass(frozen=True)
class HốcThamChiếu:
    crop_bgr: np.ndarray
    crop_mask: np.ndarray
    bounding_box: Tuple[int, int, int, int]
    contour: Tuple[Tuple[int, int], ...]


class BộTríchXuấtHốcThamChiếu:
    """Chooses the largest fully visible cavity component without stored crops."""

    def trích_xuất(self, rectified_bgr: np.ndarray, cavity_mask: np.ndarray) -> Optional[HốcThamChiếu]:
        if (
            not isinstance(rectified_bgr, np.ndarray)
            or rectified_bgr.ndim != 3
            or cavity_mask.shape != rectified_bgr.shape[:2]
        ):
            raise ValueError("rectified_bgr and cavity_mask must have matching image shapes.")
        contours, _ = cv2.findContours(cavity_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return None
        contour = max(contours, key=cv2.contourArea)
        x, y, width, height = cv2.boundingRect(contour)
        padding = max(1, round(max(width, height) * 0.04))
        x1 = max(0, x - padding)
        y1 = max(0, y - padding)
        x2 = min(rectified_bgr.shape[1], x + width + padding)
        y2 = min(rectified_bgr.shape[0], y + height + padding)
        crop_bgr = rectified_bgr[y1:y2, x1:x2].copy()
        crop_mask = cavity_mask[y1:y2, x1:x2].copy()
        serialized = tuple((int(point[0][0]), int(point[0][1])) for point in contour)
        return HốcThamChiếu(crop_bgr, crop_mask, (x1, y1, x2, y2), serialized)
