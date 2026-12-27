import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_nền_khay import BộLọcNhiễuMậtĐộ, BộTạoBaoVùngVật, BộTạoChênhLệchLab


def test_density_filter_removes_isolated_pixel_and_envelope_expands_dense_object():
    mask = np.zeros((120, 180), dtype=np.uint8)
    cv2.rectangle(mask, (70, 30), (110, 95), 255, -1)
    mask[3, 3] = 255
    dense = BộLọcNhiễuMậtĐộ().lọc(mask)
    envelope = BộTạoBaoVùngVật().tạo(dense)
    assert dense[3, 3] == 0
    assert np.count_nonzero(envelope) > np.count_nonzero(dense)


def test_lab_difference_returns_change_mask_only_inside_valid_mask():
    baseline = np.full((80, 120, 3), 60, dtype=np.uint8)
    inspection = baseline.copy()
    inspection[20:60, 50:90] = (0, 0, 230)
    valid = np.zeros((80, 120), dtype=np.uint8)
    valid[10:70, 30:110] = 255
    result = BộTạoChênhLệchLab().tạo(baseline, inspection, valid)
    assert result.mask_thô[40, 70] == 255
    assert result.mask_thô[0, 0] == 0
