import cv2
import numpy as np

from src.ai_vision.các_mô_đun.tách_nền_khay import BộPhátHiệnVậtToànKhay
from src.ai_vision.các_mô_đun.trích_xuất_hình_học import BộĐoĐộPhủTrục
from src.ai_vision.trình_bày import tạo_báo_cáo_độ_phủ, vẽ_độ_phủ_trục


def test_projection_preserves_disconnected_pixels_without_filling_holes():
    shape = (120, 180)
    pocket = np.zeros(shape, dtype=np.uint8)
    cv2.rectangle(pocket, (20, 15), (155, 105), 255, -1)
    dense = np.zeros(shape, dtype=np.uint8)
    cv2.rectangle(dense, (50, 35), (65, 75), 255, -1)
    cv2.rectangle(dense, (75, 35), (90, 75), 255, -1)
    objects = BộPhátHiệnVậtToànKhay().phát_hiện(dense, {"hốc_001": pocket})
    measurements = BộĐoĐộPhủTrục().đo(objects, {"hốc_001": pocket})

    assert sum(int(np.sum(item.pixel_theo_hàng)) for item in measurements) == np.count_nonzero(dense)
    assert sum(int(np.sum(item.pixel_theo_cột)) for item in measurements) == np.count_nonzero(dense)
    assert sum(item.số_hàng_có_thay_đổi for item in measurements) >= 41
    assert all(item.pixel_theo_hàng.dtype == np.int32 for item in measurements)
    chart = vẽ_độ_phủ_trục(np.zeros((*shape, 3), dtype=np.uint8), objects.các_vật[0], pocket, measurements[0])
    assert chart.shape[0] > shape[0]
    assert tạo_báo_cáo_độ_phủ(measurements)["schema_version"] == "axis_coverage.v1"


def test_projection_uses_pocket_derived_bounds_and_handles_unassigned_candidate():
    shape = (120, 260)
    pocket = np.zeros(shape, dtype=np.uint8)
    pocket[20:100, 20:110] = 255
    dense = np.zeros(shape, dtype=np.uint8)
    dense[40:90, 180:220] = 255
    objects = BộPhátHiệnVậtToànKhay().phát_hiện(dense, {"hốc_001": pocket})
    result = BộĐoĐộPhủTrục().đo(objects, {"hốc_001": pocket})

    assert len(result) == 1
    assert result[0].id_hốc is None
    assert result[0].hộp_hốc_xywh is None
    assert int(np.sum(result[0].pixel_theo_hàng)) == 2000
    assert int(np.sum(result[0].pixel_hốc_theo_hàng)) == 0
