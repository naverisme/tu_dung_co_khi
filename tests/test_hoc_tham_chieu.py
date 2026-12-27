import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_hốc import BộTríchXuấtHốcThamChiếu


def test_extracts_largest_visible_cavity_without_fixed_crop_coordinates():
    frame = np.zeros((120, 200, 3), dtype=np.uint8)
    mask = np.zeros(frame.shape[:2], dtype=np.uint8)
    cv2.rectangle(mask, (20, 20), (80, 105), 255, -1)
    cv2.rectangle(mask, (130, 40), (155, 70), 255, -1)

    reference = BộTríchXuấtHốcThamChiếu().trích_xuất(frame, mask)

    assert reference is not None
    assert reference.bounding_box[0] < 20
    assert reference.bounding_box[2] > 80
    assert reference.crop_mask.shape[0] > 85


def test_returns_none_when_no_visible_cavity_exists():
    frame = np.zeros((80, 100, 3), dtype=np.uint8)
    assert BộTríchXuấtHốcThamChiếu().trích_xuất(frame, np.zeros(frame.shape[:2], dtype=np.uint8)) is None
