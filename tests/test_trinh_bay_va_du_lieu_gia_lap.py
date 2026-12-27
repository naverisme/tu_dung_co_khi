import numpy as np

from src.ai_vision.dữ_liệu_giả_lập import tạo_khay_tổng_hợp
from src.ai_vision.trình_bày import vẽ_hốc_và_vật


def test_synthetic_factory_and_renderer_are_separate_from_core_logic():
    sample = tạo_khay_tổng_hợp()
    overlay = vẽ_hốc_và_vật(sample.inspection_bgr, sample.masks_hốc, sample.mask_vật_ground_truth)
    assert overlay.shape == sample.inspection_bgr.shape
    assert np.any(overlay != sample.inspection_bgr)
