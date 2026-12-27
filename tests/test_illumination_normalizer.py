import cv2
import numpy as np
import pytest

from src.ai_vision.preprocessing import IlluminationNormalizationError, IlluminationNormalizer


def test_normalizer_preserves_frame_contract_and_marks_specular_patch():
    frame = np.full((100, 160, 3), (40, 40, 40), dtype=np.uint8)
    cv2.rectangle(frame, (60, 30), (100, 65), (255, 255, 255), -1)

    result = IlluminationNormalizer().normalize(frame)

    assert result.normalized_bgr.shape == frame.shape
    assert result.normalized_bgr.dtype == np.uint8
    assert result.specular_mask.shape == frame.shape[:2]
    assert result.specular_mask[45, 80] == 255


def test_normalizer_increases_local_luminance_separation_on_low_contrast_image():
    frame = np.full((120, 160, 3), (80, 80, 80), dtype=np.uint8)
    cv2.rectangle(frame, (40, 30), (120, 90), (95, 95, 95), -1)

    result = IlluminationNormalizer().normalize(frame)

    assert result.output_luminance_std >= result.input_luminance_std


@pytest.mark.parametrize("frame", [None, np.zeros((20, 20), dtype=np.uint8), np.zeros((20, 20, 3), dtype=np.float32)])
def test_normalizer_rejects_invalid_frames(frame):
    with pytest.raises(IlluminationNormalizationError, match="INVALID_FRAME"):
        IlluminationNormalizer().normalize(frame)
