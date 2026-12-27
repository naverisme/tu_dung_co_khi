import cv2
import numpy as np
import pytest

from src.ai_vision.preprocessing import RectificationError, TrayRectifier


def _frame() -> np.ndarray:
    return np.zeros((100, 160, 3), dtype=np.uint8)


def test_rectifier_maps_all_source_corners_to_target_corners():
    frame = _frame()
    corners = ((20, 15), (140, 20), (135, 85), (15, 80))
    result = TrayRectifier((200, 120)).rectify(frame, corners)

    projected = cv2.perspectiveTransform(
        np.array(corners, dtype=np.float32).reshape((-1, 1, 2)), result.homography
    ).reshape((-1, 2))

    assert result.rectified_bgr.shape == (120, 200, 3)
    assert result.rectified_bgr.dtype == np.uint8
    assert np.allclose(projected, ((0, 0), (199, 0), (199, 119), (0, 119)), atol=0.01)


@pytest.mark.parametrize(
"corners",
[
    ((10, 10), (20, 20), (30, 30)),
    ((10, 10), (140, 20), (135, 85), (200, 80)),
    ((10, 10), (140, 20), (15, 80), (135, 85)),
    ((10, 10), (11, 10), (11, 11), (10, 11)),
],
)
def test_rectifier_rejects_invalid_quadrilaterals(corners):
    with pytest.raises(RectificationError, match="RECTIFICATION_INVALID"):
        TrayRectifier().rectify(_frame(), corners)


def test_rectifier_rejects_invalid_frame():
    with pytest.raises(RectificationError, match="INVALID_FRAME"):
        TrayRectifier().rectify(np.zeros((100, 160), dtype=np.uint8), ((20, 15), (140, 20), (135, 85), (15, 80)))
