"""VIS-03: conservative illumination normalization and glare detection."""

from dataclasses import dataclass

import cv2
import numpy as np


class IlluminationNormalizationError(ValueError):
    """Raised when an image is not a valid BGR frame."""


@dataclass(frozen=True)
class IlluminationPolicy:
    """Tunable image-only parameters; values are deliberately conservative."""

    clahe_clip_limit: float = 1.5
    clahe_tile_grid_size: int = 8
    bilateral_diameter: int = 5
    bilateral_sigma_color: float = 25.0
    bilateral_sigma_space: float = 25.0
    highlight_value_min: int = 235
    highlight_saturation_max: int = 55
    min_highlight_area_px: int = 12


@dataclass(frozen=True)
class IlluminationResult:
    normalized_bgr: np.ndarray
    specular_mask: np.ndarray
    input_luminance_std: float
    output_luminance_std: float


class IlluminationNormalizer:
    """Normalizes illumination without modifying the frame's geometry.

    The glare mask is evidence for subsequent stages; it is not inpainted here
    because inventing pixels could corrupt cavity and object boundaries.
    """

    def __init__(self, policy: IlluminationPolicy = IlluminationPolicy()):
        if policy.clahe_clip_limit <= 0 or policy.clahe_tile_grid_size < 2:
            raise ValueError("CLAHE settings must be positive and use a grid of at least 2.")
        self.policy = policy

    def normalize(self, rectified_bgr: np.ndarray) -> IlluminationResult:
        self._validate(rectified_bgr)
        lab = cv2.cvtColor(rectified_bgr, cv2.COLOR_BGR2LAB)
        luminance, channel_a, channel_b = cv2.split(lab)
        clahe = cv2.createCLAHE(
            clipLimit=self.policy.clahe_clip_limit,
            tileGridSize=(self.policy.clahe_tile_grid_size, self.policy.clahe_tile_grid_size),
        )
        enhanced_luminance = clahe.apply(luminance)
        enhanced_lab = cv2.merge((enhanced_luminance, channel_a, channel_b))
        enhanced_bgr = cv2.cvtColor(enhanced_lab, cv2.COLOR_LAB2BGR)
        normalized = cv2.bilateralFilter(
            enhanced_bgr,
            self.policy.bilateral_diameter,
            self.policy.bilateral_sigma_color,
            self.policy.bilateral_sigma_space,
        )
        specular_mask = self._specular_mask(rectified_bgr)
        return IlluminationResult(
            normalized_bgr=normalized,
            specular_mask=specular_mask,
            input_luminance_std=round(float(np.std(luminance)), 3),
            output_luminance_std=round(float(np.std(enhanced_luminance)), 3),
        )

    def _specular_mask(self, frame_bgr: np.ndarray) -> np.ndarray:
        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
        saturation = hsv[:, :, 1]
        value = hsv[:, :, 2]
        raw = (
            (value >= self.policy.highlight_value_min)
            & (saturation <= self.policy.highlight_saturation_max)
        ).astype(np.uint8) * 255
        cleaned = cv2.morphologyEx(raw, cv2.MORPH_OPEN, np.ones((3, 3), dtype=np.uint8))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(cleaned)
        filtered = np.zeros_like(cleaned)
        for label in range(1, count):
            if stats[label, cv2.CC_STAT_AREA] >= self.policy.min_highlight_area_px:
                filtered[labels == label] = 255
        return filtered

    @staticmethod
    def _validate(frame_bgr: np.ndarray) -> None:
        if not isinstance(frame_bgr, np.ndarray) or frame_bgr.size == 0:
            raise IlluminationNormalizationError("INVALID_FRAME: expected a non-empty BGR image.")
        if frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3 or frame_bgr.dtype != np.uint8:
            raise IlluminationNormalizationError("INVALID_FRAME: expected uint8 BGR pixels.")
