"""VIS-04: derive a safe tray ROI from the current rectified frame."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Tuple

import cv2
import numpy as np


class TrạngTháiROI(str, Enum):
    OK = "OK"
    ROI_UNUSABLE = "ROI_UNUSABLE"


@dataclass(frozen=True)
class ChínhSáchROI:
    """Relative thresholds only; no tray-specific pixel coordinates are stored."""

    min_valid_coverage_ratio: float = 0.65
    border_margin_fraction: float = 0.004
    min_analysis_coverage_ratio: float = 0.50


@dataclass(frozen=True)
class KếtQuảROI:
    trạng_thái: TrạngTháiROI
    tray_surface_mask: np.ndarray
    analysis_roi_mask: np.ndarray
    uncertain_mask: np.ndarray
    confidence: float
    lý_do: Tuple[str, ...] = field(default_factory=tuple)


class BộSuyRaROIDộng:
    """Builds an ROI from evidence supplied by the current perspective warp.

    `valid_warp_mask` is generated from the current homography by the rectifier:
    it is never a stored tray polygon. The narrow uncertain border is derived
    from the distance to that observed warp boundary, using a relative scale.
    """

    def __init__(self, chính_sách: ChínhSáchROI = ChínhSáchROI()):
        self.chính_sách = chính_sách

    def suy_ra(
        self,
        rectified_bgr: np.ndarray,
        valid_warp_mask: np.ndarray,
        specular_mask: Optional[np.ndarray] = None,
    ) -> KếtQuảROI:
        self._validate_frame_and_mask(rectified_bgr, valid_warp_mask)
        surface = (valid_warp_mask > 0).astype(np.uint8) * 255
        total_pixels = surface.size
        coverage = float(np.count_nonzero(surface)) / max(1, total_pixels)
        empty = np.zeros_like(surface)
        if coverage < self.chính_sách.min_valid_coverage_ratio:
            return KếtQuảROI(
                TrạngTháiROI.ROI_UNUSABLE,
                surface,
                empty,
                surface,
                round(coverage, 4),
                ("valid_warp_coverage_too_small",),
            )

        margin = max(1, round(np.sqrt(np.count_nonzero(surface)) * self.chính_sách.border_margin_fraction))
        distance = cv2.distanceTransform(surface, cv2.DIST_L2, 3)
        warp_edge_uncertain = ((surface > 0) & (distance <= margin)).astype(np.uint8) * 255
        uncertain = warp_edge_uncertain
        if specular_mask is not None:
            if specular_mask.shape != surface.shape:
                raise ValueError("specular_mask must match the rectified frame shape.")
            uncertain = cv2.bitwise_or(uncertain, (specular_mask > 0).astype(np.uint8) * 255)
        analysis = cv2.bitwise_and(surface, cv2.bitwise_not(uncertain))
        analysis_coverage = float(np.count_nonzero(analysis)) / max(1, total_pixels)
        if analysis_coverage < self.chính_sách.min_analysis_coverage_ratio:
            return KếtQuảROI(
                TrạngTháiROI.ROI_UNUSABLE,
                surface,
                empty,
                uncertain,
                round(analysis_coverage, 4),
                ("analysis_roi_coverage_too_small",),
            )
        confidence = min(1.0, analysis_coverage / coverage)
        return KếtQuảROI(
            TrạngTháiROI.OK,
            surface,
            analysis,
            uncertain,
            round(confidence, 4),
        )

    @staticmethod
    def valid_warp_mask(
        raw_shape: Tuple[int, ...],
        homography: np.ndarray,
        target_size: Tuple[int, int],
    ) -> np.ndarray:
        """Project the observed raw-frame extent through the current homography."""
        if len(raw_shape) < 2:
            raise ValueError("raw_shape must include height and width.")
        height, width = raw_shape[:2]
        source_valid = np.full((height, width), 255, dtype=np.uint8)
        return cv2.warpPerspective(
            source_valid,
            np.asarray(homography, dtype=np.float64),
            target_size,
            flags=cv2.INTER_NEAREST,
            borderMode=cv2.BORDER_CONSTANT,
        )

    @staticmethod
    def _validate_frame_and_mask(frame_bgr: np.ndarray, valid_warp_mask: np.ndarray) -> None:
        if not isinstance(frame_bgr, np.ndarray) or frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3:
            raise ValueError("rectified_bgr must be a BGR image.")
        if frame_bgr.dtype != np.uint8 or frame_bgr.size == 0:
            raise ValueError("rectified_bgr must be a non-empty uint8 image.")
        if not isinstance(valid_warp_mask, np.ndarray) or valid_warp_mask.shape != frame_bgr.shape[:2]:
            raise ValueError("valid_warp_mask must match the rectified frame height and width.")
