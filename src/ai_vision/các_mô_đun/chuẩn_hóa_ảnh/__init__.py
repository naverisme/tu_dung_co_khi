"""Mô-đun kiểm tra BGR, khử méo lens và chuẩn hóa ảnh đầu vào."""

from src.ai_vision.preprocessing.frame_normalizer import (
    CameraCalibration,
    FrameNormalizationError,
    FrameNormalizationResult,
    FrameNormalizer,
)

__all__ = [
    "CameraCalibration",
    "FrameNormalizationError",
    "FrameNormalizationResult",
    "FrameNormalizer",
]
