import cv2
import numpy as np
import pytest

from src.ai_vision.các_mô_đun.tách_nền_khay import BộPhátHiệnVậtToànKhay
from src.ai_vision.trình_bày import vẽ_vật_toàn_khay


def _pockets() -> dict[str, np.ndarray]:
    left = np.zeros((150, 300), dtype=np.uint8)
    right = np.zeros_like(left)
    cv2.rectangle(left, (20, 20), (100, 120), 255, -1)
    cv2.rectangle(right, (200, 20), (280, 120), 255, -1)
    return {"left": left, "right": right}


def test_detects_assigned_and_fully_outside_objects_before_pocket_classification():
    dense = np.zeros((150, 300), dtype=np.uint8)
    cv2.rectangle(dense, (40, 40), (75, 80), 255, -1)
    cv2.rectangle(dense, (130, 45), (160, 85), 255, -1)
    result = BộPhátHiệnVậtToànKhay().phát_hiện(dense, _pockets())

    assert len(result.các_vật) == 2
    by_assignment = {candidate.id_hốc: candidate for candidate in result.các_vật}
    assert set(by_assignment) == {"left", None}
    assert by_assignment[None].pixel_lõi > 0
    assert result.mask_bao_toàn_khay[65, 145] == 255
    assert result.mask_bao_toàn_khay[65, 55] == 255
    assert np.count_nonzero(dense[:, 130:161]) > 0


def test_partial_overlap_keeps_whole_candidate_and_reports_outside_fraction():
    dense = np.zeros((150, 300), dtype=np.uint8)
    cv2.rectangle(dense, (85, 45), (125, 85), 255, -1)
    result = BộPhátHiệnVậtToànKhay().phát_hiện(dense, _pockets())

    assert len(result.các_vật) == 1
    candidate = result.các_vật[0]
    assert candidate.id_hốc == "left"
    assert 0 < candidate.tỷ_lệ_trong_hốc < 1
    assert candidate.mask_bao[65, 115] == 255


def test_small_changes_are_retained_for_review_but_not_promoted_to_objects():
    dense = np.zeros((150, 300), dtype=np.uint8)
    cv2.rectangle(dense, (38, 44), (75, 84), 255, -1)
    dense[10, 150] = 255
    result = BộPhátHiệnVậtToànKhay().phát_hiện(dense, _pockets())

    assert len(result.các_vật) == 1
    assert result.mask_thay_đổi_nhỏ[10, 150] == 255
    assert result.mask_bao_toàn_khay[10, 150] == 0
    image = np.zeros((150, 300, 3), dtype=np.uint8)
    overlay = vẽ_vật_toàn_khay(image, _pockets(), result)
    assert np.count_nonzero(overlay) > 0
    assert not np.any(image)


def test_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        BộPhátHiệnVậtToànKhay().phát_hiện(np.zeros((20, 30, 3), dtype=np.uint8), _pockets())
