import numpy as np
import pytest

from src.ai_vision.các_mô_đun.trích_xuất_hình_học.đo_phủ_kích_thước import (
    DungSaiPhủ, đo_phủ_kích_thước, so_sánh_phủ_kích_thước,
)
from src.ai_vision.dữ_liệu_giả_lập import biến_đổi_mask_vật


def sample():
    pocket = np.zeros((320, 320), np.uint8)
    pocket[60:260, 80:240] = 255
    core = np.zeros_like(pocket)
    core[80:240, 100:220] = 255
    return pocket, core


def test_pixel_holes_do_not_require_filling_and_small_noise_does_not_set_span():
    pocket, core = sample()
    perforated = core.copy()
    perforated[100:220:2, 120:200] = 0
    perforated[20, 20] = 255
    first = đo_phủ_kích_thước(core, pocket)
    second = đo_phủ_kích_thước(perforated, pocket)
    assert second.pixel_vật < first.pixel_vật
    assert second.phủ_ngang == pytest.approx(first.phủ_ngang, abs=0.01)
    assert second.phủ_dọc == pytest.approx(first.phủ_dọc, abs=0.01)


@pytest.mark.parametrize("scale", [0.8, 1.2])
def test_size_change_differs_from_position_change(scale):
    pocket, core = sample()
    reference = đo_phủ_kích_thước(core, pocket)
    policy = DungSaiPhủ(0.10, 0.10, 0.05)
    scaled = đo_phủ_kích_thước(biến_đổi_mask_vật(core, tỷ_lệ=scale), pocket)
    resized = so_sánh_phủ_kích_thước(reference, scaled, policy)
    assert resized.trạng_thái_kích_thước == "NGOAI_DUNG_SAI_DO_PHU"
    assert resized.tỷ_lệ_ngang_so_mẫu == pytest.approx(scale, abs=0.02)
    assert resized.tỷ_lệ_dọc_so_mẫu == pytest.approx(scale, abs=0.02)
    moved = đo_phủ_kích_thước(biến_đổi_mask_vật(core, dịch_x=30), pocket)
    shifted = so_sánh_phủ_kích_thước(reference, moved, policy)
    assert shifted.trạng_thái_kích_thước == "DAT_DO_PHU"
    assert shifted.trạng_thái_vị_trí == "LECH_TAM"
    assert moved.phủ_ngang_trong_hốc < moved.phủ_ngang


def test_oversize_is_not_hidden_by_clipping_to_pocket():
    pocket, core = sample()
    full = đo_phủ_kích_thước(biến_đổi_mask_vật(core, tỷ_lệ=1.5), pocket)
    assert full.phủ_ngang > 1
    assert full.phủ_dọc > 1
    assert full.phủ_ngang_trong_hốc <= 1
    assert full.phủ_dọc_trong_hốc <= 1


def test_missing_policy_empty_mask_and_frame_truncation_never_pass():
    pocket, core = sample()
    reference = đo_phủ_kích_thước(core, pocket)
    assert so_sánh_phủ_kích_thước(reference, reference).trạng_thái_kích_thước == "CHUA_CO_DUNG_SAI"
    empty = đo_phủ_kích_thước(np.zeros_like(core), pocket)
    assert so_sánh_phủ_kích_thước(reference, empty).trạng_thái_kích_thước == "KHONG_CO_UNG_VIEN"
    clipped = đo_phủ_kích_thước(biến_đổi_mask_vật(core, dịch_x=110), pocket)
    assert so_sánh_phủ_kích_thước(reference, clipped, DungSaiPhủ(0.1, 0.1, 0.05)).trạng_thái_kích_thước == "CAN_XAC_NHAN_BIEN_ANH"


def test_tolerances_and_estimators_must_be_valid():
    pocket, core = sample()
    with pytest.raises(ValueError):
        DungSaiPhủ(float("nan"), 0.1, 0.05)
    with pytest.raises(ValueError):
        đo_phủ_kích_thước(core, pocket, phân_vị_bỏ_mỗi_đuôi=0.5)
    with pytest.raises(ValueError):
        so_sánh_phủ_kích_thước(đo_phủ_kích_thước(core, pocket), đo_phủ_kích_thước(core, pocket, 0.01))
