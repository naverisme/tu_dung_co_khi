import cv2
import numpy as np
import pytest

from src.ai_vision.các_mô_đun.tách_nền_khay import BộCănChỉnhNền


def test_aligns_using_background_while_object_changes_inside_pocket():
    random = np.random.default_rng(7)
    texture = random.integers(20, 200, (120, 180, 3), dtype=np.uint8)
    baseline = cv2.GaussianBlur(texture, (5, 5), 0)
    inspection = cv2.warpAffine(baseline, np.float32([[1, 0, 2], [0, 1, -1]]), (180, 120))
    inspection[40:80, 65:115] = (0, 0, 255)
    stable = np.full((120, 180), 255, dtype=np.uint8)
    stable[30:90, 50:130] = 0

    result = BộCănChỉnhNền().căn_chỉnh(baseline, inspection, stable)

    with pytest.raises(ValueError, match="Could not align"):
        BộCănChỉnhNền().căn_chỉnh(baseline, inspection)
    assert result.tương_quan_ecc > 0.6
    assert abs(float(result.ma_trận_warp[0, 2]) - 2) < 0.5
    assert abs(float(result.ma_trận_warp[1, 2]) + 1) < 0.5


def test_rejects_empty_background_mask():
    image = np.full((30, 40, 3), 70, dtype=np.uint8)
    with pytest.raises(ValueError, match="Stable-background mask"):
        BộCănChỉnhNền().căn_chỉnh(image, image, np.zeros((30, 40), dtype=np.uint8))


def test_fast_ecc_tolerance_preserves_translation_on_textured_background():
    rng = np.random.default_rng(99)
    baseline = cv2.GaussianBlur(rng.integers(0, 256, (160, 210, 3), np.uint8), (5, 5), 0)
    inspection = cv2.warpAffine(baseline, np.float32([[1, 0, 3], [0, 1, -2]]), (210, 160))
    stable = np.full((160, 210), 255, np.uint8)
    stable[45:105, 75:135] = 0
    inspection[55:95, 85:125] = (20, 30, 240)

    baseline_gray = cv2.cvtColor(baseline, cv2.COLOR_BGR2GRAY)
    inspection_gray = cv2.cvtColor(inspection, cv2.COLOR_BGR2GRAY)
    original_score, original_warp = cv2.findTransformECC(
        baseline_gray, inspection_gray, np.eye(2, 3, dtype=np.float32),
        cv2.MOTION_EUCLIDEAN, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-6),
        inputMask=stable)
    faster = BộCănChỉnhNền().căn_chỉnh(baseline, inspection, stable)

    assert abs(faster.tương_quan_ecc - original_score) < 1e-4
    assert np.max(np.abs(faster.ma_trận_warp - original_warp)) < 0.1


def test_alignment_uses_one_ecc_call_with_relaxed_convergence(monkeypatch):
    image = np.full((36, 48, 3), 75, np.uint8)
    stable = np.full(image.shape[:2], 255, np.uint8)
    calls = []

    def fake_ecc(_base, _current, warp, _mode, criteria, inputMask):
        assert inputMask is stable
        calls.append(criteria)
        return 0.92, warp

    monkeypatch.setattr(cv2, "findTransformECC", fake_ecc)
    result = BộCănChỉnhNền().căn_chỉnh(image, image, stable)

    assert result.tương_quan_ecc == 0.92
    assert calls == [(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-5)]
