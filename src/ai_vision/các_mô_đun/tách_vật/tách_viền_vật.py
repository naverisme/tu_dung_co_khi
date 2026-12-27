"""VIS-07: extract visible object contours from a dynamic tray ROI."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Tuple

import cv2
import numpy as np


class TrạngTháiTáchVật(str, Enum):
    OK = "OK"
    NO_OBJECT_FOUND = "NO_OBJECT_FOUND"


@dataclass(frozen=True)
class ChínhSáchTáchVật:
    metallic_value_min: int = 145
    metallic_saturation_max: int = 70
    wood_hue_min: int = 8
    wood_hue_max: int = 38
    wood_saturation_min: int = 80
    wood_saturation_max: int = 220
    wood_value_min: int = 90
    min_component_area_ratio: float = 0.002


@dataclass(frozen=True)
class KếtQuảTáchVật:
    trạng_thái: TrạngTháiTáchVật
    object_mask: np.ndarray
    edge_map: np.ndarray
    object_contours: Tuple[Tuple[Tuple[int, int], ...], ...]
    confidence: float
    lý_do: Tuple[str, ...] = field(default_factory=tuple)


class BộTáchViềnVật:
    """Uses material cues for the test fixture; baseline subtraction can replace it."""

    def __init__(self, chính_sách: ChínhSáchTáchVật = ChínhSáchTáchVật()):
        self.chính_sách = chính_sách

    def tách(
        self,
        rectified_bgr: np.ndarray,
        analysis_roi_mask: np.ndarray,
        cavity_mask: np.ndarray,
        uncertain_mask: np.ndarray,
    ) -> KếtQuảTáchVật:
        self._validate(rectified_bgr, analysis_roi_mask, cavity_mask, uncertain_mask)
        hsv = cv2.cvtColor(rectified_bgr, cv2.COLOR_BGR2HSV)
        saturation, value = hsv[:, :, 1], hsv[:, :, 2]
        metallic = ((saturation <= self.chính_sách.metallic_saturation_max) & (value >= self.chính_sách.metallic_value_min)).astype(np.uint8) * 255
        wood = cv2.inRange(
            hsv,
            np.array([self.chính_sách.wood_hue_min, self.chính_sách.wood_saturation_min, self.chính_sách.wood_value_min]),
            np.array([self.chính_sách.wood_hue_max, self.chính_sách.wood_saturation_max, 255]),
        )
        # Glare is uncertain for measurement, but it can still be part of a
        # metallic tool. Keep it here and let the comparison stage lower the
        # confidence instead of cutting a tool head out of its contour.
        permitted = analysis_roi_mask.copy()
        wood = cv2.bitwise_and(wood, permitted)
        wood[cavity_mask > 0] = 0
        kernel_side = max(3, int(round(min(wood.shape) * 0.012)) | 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_side, kernel_side))
        wood_seed = cv2.morphologyEx(wood, cv2.MORPH_OPEN, kernel)
        cavity_reach = cv2.dilate(
            cavity_mask,
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_side * 7, kernel_side * 7)),
        )
        wood_seed = self._keep_components_touching(wood_seed, cavity_reach)
        seed_reach = cv2.dilate(wood_seed, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_side * 3, kernel_side * 3)))
        attached_metal = cv2.bitwise_and(metallic, seed_reach)
        raw = cv2.bitwise_or(wood_seed, attached_metal)
        raw = cv2.bitwise_and(raw, permitted)
        raw[cavity_mask > 0] = 0
        cleaned = cv2.morphologyEx(raw, cv2.MORPH_CLOSE, kernel)
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel)
        components, labels, stats, _ = cv2.connectedComponentsWithStats(cleaned)
        minimum_area = max(1, round(np.count_nonzero(permitted) * self.chính_sách.min_component_area_ratio))
        mask = np.zeros_like(cleaned)
        for label in range(1, components):
            x = stats[label, cv2.CC_STAT_LEFT]
            y = stats[label, cv2.CC_STAT_TOP]
            width = stats[label, cv2.CC_STAT_WIDTH]
            height = stats[label, cv2.CC_STAT_HEIGHT]
            touches_frame_edge = x == 0 or y == 0 or x + width >= mask.shape[1] or y + height >= mask.shape[0]
            if stats[label, cv2.CC_STAT_AREA] >= minimum_area and not touches_frame_edge:
                mask[labels == label] = 255
        gray = cv2.cvtColor(rectified_bgr, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(cv2.bilateralFilter(gray, 5, 35, 35), 45, 130)
        edge_map = cv2.bitwise_and(edges, mask)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        serialized = tuple(tuple((int(point[0][0]), int(point[0][1])) for point in contour) for contour in contours)
        if not serialized:
            return KếtQuảTáchVật(TrạngTháiTáchVật.NO_OBJECT_FOUND, mask, edge_map, (), 0.0, ("no_material_foreground",))
        foreground_ratio = float(np.count_nonzero(mask)) / max(1, np.count_nonzero(permitted))
        confidence = min(1.0, 0.55 + min(0.35, foreground_ratio * 3.0) + min(0.10, len(serialized) * 0.03))
        return KếtQuảTáchVật(TrạngTháiTáchVật.OK, mask, edge_map, serialized, round(confidence, 4))

    @staticmethod
    def _keep_components_touching(mask: np.ndarray, evidence: np.ndarray) -> np.ndarray:
        count, labels, _, _ = cv2.connectedComponentsWithStats(mask)
        kept = np.zeros_like(mask)
        for label in range(1, count):
            component = labels == label
            if np.any(evidence[component] > 0):
                kept[component] = 255
        return kept

    @staticmethod
    def _validate(frame: np.ndarray, *masks: np.ndarray) -> None:
        if not isinstance(frame, np.ndarray) or frame.ndim != 3 or frame.shape[2] != 3 or frame.dtype != np.uint8:
            raise ValueError("rectified_bgr must be a uint8 BGR image.")
        if any(not isinstance(mask, np.ndarray) or mask.shape != frame.shape[:2] for mask in masks):
            raise ValueError("all masks must match the rectified frame.")
