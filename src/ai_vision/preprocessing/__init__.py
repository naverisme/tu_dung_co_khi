"""Image preprocessing primitives shared by the vision pipeline."""

from .frame_normalizer import (
    CameraCalibration,
    FrameNormalizationError,
    FrameNormalizationResult,
    FrameNormalizer,
)
from .tray_rectifier import RectificationError, RectificationResult, TrayRectifier
from .illumination_normalizer import (
    IlluminationNormalizationError,
    IlluminationPolicy,
    IlluminationResult,
    IlluminationNormalizer,
)

__all__ = [
    "CameraCalibration",
    "FrameNormalizationError",
    "FrameNormalizationResult",
    "FrameNormalizer",
    "RectificationError",
    "RectificationResult",
    "TrayRectifier",
    "IlluminationNormalizationError",
    "IlluminationPolicy",
    "IlluminationResult",
    "IlluminationNormalizer",
]
