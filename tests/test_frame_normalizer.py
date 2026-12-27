import cv2
import numpy as np
import pytest

from src.ai_vision.preprocessing import (
    CameraCalibration,
    FrameNormalizationError,
    FrameNormalizer,
)


def _calibration(width: int = 120, height: int = 80) -> CameraCalibration:
    return CameraCalibration(
        camera_id="test_camera",
        calibration_id="test-cal-v1",
        image_size=(width, height),
        camera_matrix=np.array([[100.0, 0.0, width / 2], [0.0, 100.0, height / 2], [0.0, 0.0, 1.0]]),
        distortion_coefficients=np.zeros(5),
    )


def test_normalizer_copies_a_valid_frame_when_calibration_is_unavailable():
    raw = np.full((80, 120, 3), 42, dtype=np.uint8)

    result = FrameNormalizer().normalize(raw)

    assert result.calibration_applied is False
    assert result.calibration_id is None
    assert np.array_equal(result.undistorted_bgr, raw)
    assert result.undistorted_bgr is not raw


def test_normalizer_applies_calibration_without_changing_shape_or_dtype():
    raw = np.zeros((80, 120, 3), dtype=np.uint8)
    cv2.line(raw, (10, 10), (100, 60), (255, 255, 255), 2)

    result = FrameNormalizer(_calibration()).normalize(raw)

    assert result.calibration_applied is True
    assert result.calibration_id == "test-cal-v1"
    assert result.undistorted_bgr.shape == raw.shape
    assert result.undistorted_bgr.dtype == np.uint8
    assert np.array_equal(result.undistorted_bgr, raw)


@pytest.mark.parametrize(
"frame",
[
    None,
    np.array([], dtype=np.uint8),
    np.zeros((30, 30), dtype=np.uint8),
    np.zeros((30, 30, 4), dtype=np.uint8),
    np.zeros((30, 30, 3), dtype=np.float32),
],
)
def test_normalizer_rejects_invalid_frames(frame):
    with pytest.raises(FrameNormalizationError, match="INVALID_FRAME"):
        FrameNormalizer().normalize(frame)


def test_normalizer_rejects_frame_with_different_calibration_resolution():
    with pytest.raises(FrameNormalizationError, match="FRAME_SIZE_MISMATCH"):
        FrameNormalizer(_calibration()).normalize(np.zeros((81, 120, 3), dtype=np.uint8))
