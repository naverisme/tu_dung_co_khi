"""VIS-05: extract visible coloured cavity floors within a dynamic ROI."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Tuple

import cv2
import numpy as np


class TrạngTháiTáchHốc(str, Enum):
    OK = "OK"
    NO_CAVITY_FOUND = "NO_CAVITY_FOUND"
    INVALID_INPUT = "INVALID_INPUT"


@dataclass(frozen=True)
class ChínhSáchTáchHốc:
    """Colour ranges are material cues, never coordinates of a tray or slot."""

    cyan_hue_min: int = 75
    cyan_hue_max: int = 135
    min_saturation: int = 45
    min_value: int = 35
    min_component_area_ratio: float = 0.001


@dataclass(frozen=True)
class KếtQuảTáchHốc:
    trạng_thái: TrạngTháiTáchHốc
    cavity_mask: np.ndarray
    pocket_contours: Tuple[Tuple[Tuple[int, int], ...], ...]
    confidence: float
    lý_do: Tuple[str, ...] = field(default_factory=tuple)


class BộTáchHốcMàu:
    """Segments visible cyan/blue cavity floor from the current ROI.

    It deliberately reports only observed floor. A tool hiding a cavity is not
    hallucinated as an empty pocket; the later baseline/foreground stage handles
    the occupied state.
    """

    def __init__(self, chính_sách: ChínhSáchTáchHốc = ChínhSáchTáchHốc()):
        self.chính_sách = chính_sách

    def tách(
        self,
        rectified_bgr: np.ndarray,
        analysis_roi_mask: np.ndarray,
        uncertain_mask: np.ndarray,
    ) -> KếtQuảTáchHốc:
        if not self._valid_inputs(rectified_bgr, analysis_roi_mask, uncertain_mask):
            empty = np.zeros(rectified_bgr.shape[:2] if isinstance(rectified_bgr, np.ndarray) and rectified_bgr.ndim >= 2 else (0, 0), dtype=np.uint8)
            return KếtQuảTáchHốc(TrạngTháiTáchHốc.INVALID_INPUT, empty, (), 0.0, ("invalid_frame_or_mask",))

        hsv = cv2.cvtColor(rectified_bgr, cv2.COLOR_BGR2HSV)
        raw = cv2.inRange(
            hsv,
            np.array([self.chính_sách.cyan_hue_min, self.chính_sách.min_saturation, self.chính_sách.min_value]),
            np.array([self.chính_sách.cyan_hue_max, 255, 255]),
        )
        permitted = cv2.bitwise_and(analysis_roi_mask, cv2.bitwise_not(uncertain_mask))
        raw = cv2.bitwise_and(raw, permitted)
        kernel_side = max(3, int(round(min(raw.shape) * 0.007)) | 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_side, kernel_side))
        cleaned = cv2.morphologyEx(raw, cv2.MORPH_OPEN, kernel)
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, kernel)

        count, labels, stats, _ = cv2.connectedComponentsWithStats(cleaned)
        minimum_area = max(1, round(np.count_nonzero(permitted) * self.chính_sách.min_component_area_ratio))
        cavity_mask = np.zeros_like(cleaned)
        for label in range(1, count):
            if stats[label, cv2.CC_STAT_AREA] >= minimum_area:
                cavity_mask[labels == label] = 255
        contours, _ = cv2.findContours(cavity_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        serialized = tuple(
            tuple((int(point[0][0]), int(point[0][1])) for point in contour)
            for contour in contours
        )
        if not serialized:
            return KếtQuảTáchHốc(TrạngTháiTáchHốc.NO_CAVITY_FOUND, cavity_mask, (), 0.0, ("no_visible_coloured_cavity_floor",))
        visible_ratio = float(np.count_nonzero(cavity_mask)) / max(1, np.count_nonzero(permitted))
        confidence = min(1.0, 0.5 + min(0.5, visible_ratio * 4.0))
        return KếtQuảTáchHốc(TrạngTháiTáchHốc.OK, cavity_mask, serialized, round(confidence, 4))

    @staticmethod
    def _valid_inputs(frame: np.ndarray, roi: np.ndarray, uncertain: np.ndarray) -> bool:
        return (
            isinstance(frame, np.ndarray)
            and frame.ndim == 3
            and frame.shape[2] == 3
            and frame.dtype == np.uint8
            and isinstance(roi, np.ndarray)
            and isinstance(uncertain, np.ndarray)
            and roi.shape == frame.shape[:2]
            and uncertain.shape == frame.shape[:2]
        )
