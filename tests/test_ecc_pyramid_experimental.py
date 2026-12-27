"""Experimental initializer cannot bypass full-resolution refinement or quality."""

import cv2
import numpy as np
import pytest

from src.ai_vision.các_mô_đun.tách_nền_khay.căn_chỉnh_nền import BộCănChỉnhNền
from src.ai_vision.các_mô_đun.tách_nền_khay.căn_chỉnh_đa_tỷ_lệ import ecc_đa_tỷ_lệ


@pytest.mark.parametrize("shape", [(768, 1024), (769, 1025)])
def test_pyramid_recovers_known_rotation_translation_with_full_resolution_output(shape):
    h, w = shape
    base = cv2.GaussianBlur(np.random.default_rng(120).integers(20, 210, (h, w, 3), np.uint8), (5, 5), 0)
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), .7, 1).astype(np.float32)
    matrix[:, 2] += [3, -2]
    current = cv2.warpAffine(base, matrix, (w, h))
    stable = np.full(shape, 255, np.uint8)
    stable[:30] = stable[-30:] = 0
    stable[:, :30] = stable[:, -30:] = 0
    before = stable.copy()
    result = BộCănChỉnhNền("ECC_PYRAMID_EXPERIMENTAL").căn_chỉnh(base, current, stable)
    corners = np.float32([[[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]]])
    predicted = cv2.transform(corners, result.ma_trận_warp)
    expected = cv2.transform(corners, matrix)
    assert np.max(np.linalg.norm(predicted - expected, axis=2)) < .2
    assert result.ảnh_đã_căn_chỉnh.shape == base.shape and result.tương_quan_ecc > .95
    assert np.array_equal(stable, before)


def test_coarse_failure_falls_back_and_never_skips_full_ecc(monkeypatch):
    gray = np.zeros((800, 1000), np.uint8)
    stable = np.full(gray.shape, 255, np.uint8)
    calls = []
    def fake(base, current, warp, motion, criteria, inputMask=None):
        calls.append((base.shape, criteria, inputMask))
        if base.shape != gray.shape:
            raise cv2.error("coarse failed")
        assert np.array_equal(warp, np.eye(2, 3, dtype=np.float32))
        return .92, warp
    monkeypatch.setattr(cv2, "findTransformECC", fake)
    correlation, _ = ecc_đa_tỷ_lệ(gray, gray, stable)
    assert correlation == .92 and len(calls) == 2
    assert calls[-1][1][1:] == (100, 1e-5) and calls[-1][2] is stable


def test_full_refinement_failure_retries_original_identity_path(monkeypatch):
    gray = np.zeros((800, 1000), np.uint8)
    calls = []
    def fake(base, current, warp, motion, criteria, inputMask=None):
        calls.append(warp.copy())
        if base.shape != gray.shape:
            warp[0, 2] = 2
            return .99, warp
        if warp[0, 2] != 0:
            raise cv2.error("bad initializer")
        return .9, warp
    monkeypatch.setattr(cv2, "findTransformECC", fake)
    assert ecc_đa_tỷ_lệ(gray, gray, None)[0] == .9
    assert len(calls) == 3 and calls[1][0, 2] == 4 and calls[-1][0, 2] == 0


def test_existing_default_is_not_pyramid():
    assert BộCănChỉnhNền().method == "ECC_EUCLIDEAN"
