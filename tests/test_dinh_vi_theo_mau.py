import cv2
import numpy as np
import pytest

from src.ai_vision.các_mô_đun.định_vị_khay.định_vị_theo_mẫu import định_vị_theo_mẫu


def test_current_frame_corners_follow_perspective_change():
    cv2.setRNGSeed(7)
    rng = np.random.default_rng(47)
    baseline = rng.integers(0, 256, (360, 520, 3), dtype=np.uint8)
    baseline = cv2.GaussianBlur(baseline, (3, 3), 0)
    corners = np.float32([[50, 50], [450, 50], [450, 300], [50, 300]])
    expected = np.float32([[62, 61], [440, 42], [461, 301], [69, 315]])
    transform = cv2.getPerspectiveTransform(corners, expected)
    current = cv2.warpPerspective(baseline, transform, (520, 360))

    located = định_vị_theo_mẫu(baseline, current, corners)

    assert np.max(np.linalg.norm(located.góc - expected, axis=1)) < 1.5
    assert located.số_inlier >= 8
    assert located.tỷ_lệ_phủ_inlier >= 0.20
    assert not np.allclose(located.góc, corners)


def test_blank_frame_has_no_fixed_coordinate_fallback():
    blank = np.zeros((360, 520, 3), np.uint8)
    corners = np.float32([[50, 50], [450, 50], [450, 300], [50, 300]])
    with pytest.raises(ValueError, match="No features"):
        định_vị_theo_mẫu(blank, blank, corners)


def test_invalid_setup_polygon_is_rejected():
    blank = np.zeros((360, 520, 3), np.uint8)
    crossed = np.float32([[50, 50], [450, 300], [450, 50], [50, 300]])
    with pytest.raises(ValueError, match="convex"):
        định_vị_theo_mẫu(blank, blank, crossed)
