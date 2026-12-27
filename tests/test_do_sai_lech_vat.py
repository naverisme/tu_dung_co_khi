import cv2
import numpy as np

from src.ai_vision.các_mô_đun.trích_xuất_hình_học import đo_sai_lệch_vật
from src.ai_vision.dữ_liệu_giả_lập import biến_đổi_mask_vật


def test_detects_translation_even_when_object_partly_leaves_pocket():
    pocket = np.zeros((120, 160), dtype=np.uint8)
    reference = np.zeros_like(pocket)
    cv2.rectangle(pocket, (45, 20), (115, 100), 255, -1)
    cv2.rectangle(reference, (70, 30), (100, 90), 255, -1)
    shifted = biến_đổi_mask_vật(reference, dịch_x=30)

    metrics = đo_sai_lệch_vật(reference, shifted, pocket)
    assert 0.40 < metrics.lệch_tâm_ngang_theo_rộng_hốc < 0.45
    assert metrics.tỷ_lệ_vật_trong_hốc < 1.0
    assert abs(metrics.tỷ_lệ_diện_tích_so_mẫu - 1.0) < 0.01


def test_detects_scale_change_without_reporting_large_center_shift():
    pocket = np.zeros((120, 160), dtype=np.uint8)
    reference = np.zeros_like(pocket)
    cv2.rectangle(pocket, (45, 20), (115, 100), 255, -1)
    cv2.rectangle(reference, (70, 30), (100, 90), 255, -1)
    enlarged = biến_đổi_mask_vật(reference, tỷ_lệ=1.2)

    metrics = đo_sai_lệch_vật(reference, enlarged, pocket)
    assert metrics.tỷ_lệ_diện_tích_so_mẫu > 1.3
    assert metrics.tỷ_lệ_rộng_so_mẫu > 1.1
    assert abs(metrics.lệch_tâm_ngang_theo_rộng_hốc) < 0.02


def test_pocket_local_axes_measure_shift_along_rotated_cavity():
    pocket = np.zeros((180, 180), dtype=np.uint8)
    reference = np.zeros_like(pocket)
    cv2.line(pocket, (35, 145), (145, 35), 255, 36)
    cv2.line(reference, (55, 125), (125, 55), 255, 15)
    moved = biến_đổi_mask_vật(reference, dịch_x=10, dịch_y=-10)

    metrics = đo_sai_lệch_vật(reference, moved, pocket)
    assert metrics.độ_ổn_định_trục_hốc > 2.0
    assert abs(metrics.lệch_tâm_dọc_trục_hốc) > 0.05
    assert abs(metrics.lệch_tâm_ngang_trục_hốc) < 0.01
