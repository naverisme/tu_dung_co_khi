"""Local quality optimization must preserve the exact pocket ring."""

import cv2
import numpy as np

from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.ánh_sáng_từng_hốc import _vành_quanh_hốc


def test_cropped_dilation_matches_full_frame_at_edges_and_interior():
    shape = (250, 400)
    polygons = [
        [[0, 0], [55, 4], [48, 61], [0, 54]],
        [[135, 87], [277, 75], [292, 169], [149, 178]],
        [[355, 202], [399, 204], [399, 249], [345, 245]],
    ]
    for points in polygons:
        mask = np.zeros(shape, np.uint8)
        cv2.fillPoly(mask, [np.asarray(points, np.int32)], 255)
        for radius in (1, 5, 27):
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,
                                               (radius * 2 + 1, radius * 2 + 1))
            expected = cv2.dilate(mask, kernel)
            actual = _vành_quanh_hốc(mask, kernel, radius)
            assert np.array_equal(actual, expected)


def test_large_kernel_keeps_sparse_and_non_255_masks_exact():
    rng = np.random.default_rng(192)
    mask = np.zeros((360, 510), np.uint8)
    ys = rng.integers(0, mask.shape[0], 80)
    xs = rng.integers(0, mask.shape[1], 80)
    mask[ys, xs] = 1
    radius = 36
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,
                                       (radius * 2 + 1, radius * 2 + 1))

    expected = cv2.dilate(np.uint8(mask > 0) * 255, kernel)
    actual = _vành_quanh_hốc(mask, kernel, radius)

    assert np.array_equal(actual, expected)
