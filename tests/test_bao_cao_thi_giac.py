import json

import numpy as np

from src.ai_vision.các_mô_đun.tách_nền_khay import KếtQuảMộtHốc, TrạngTháiHốc
from src.ai_vision.trình_bày import tạo_báo_cáo_dữ_liệu, vẽ_trạng_thái_hốc


def test_visual_report_does_not_mutate_frame_and_structured_data_is_serializable():
    frame = np.zeros((40, 60, 3), dtype=np.uint8)
    pocket = np.zeros((40, 60), dtype=np.uint8)
    pocket[5:35, 15:45] = 255
    object_mask = np.zeros_like(pocket)
    object_mask[12:28, 22:38] = 255
    item = KếtQuảMộtHốc("hốc_001", TrạngTháiHốc.CÓ_VẬT_CẦN_KIỂM, 0.28444, 256, 900)

    overlay = vẽ_trạng_thái_hốc(frame, {item.id_hốc: pocket}, (item,), object_mask)
    assert np.count_nonzero(overlay) > 0
    assert np.count_nonzero(frame) == 0

    report = tạo_báo_cáo_dữ_liệu(
        nguồn_ảnh={"baseline": "empty.png", "inspection": "current.png"},
        độ_phân_giải=(60, 40),
        ecc=0.9,
        ngưỡng_delta=50,
        dịch_lab=(0.0, 0.0, 0.0),
        masks_hốc={item.id_hốc: pocket},
        trạng_thái=(item,),
        mask_thô=object_mask,
        mask_dày=object_mask,
        mask_bao=object_mask,
        artifacts={"hốc_001_mask": "hốc_001_mask.png"},
        góc_baseline=np.zeros((4, 2), dtype=np.float32),
        góc_kiểm_tra=np.zeros((4, 2), dtype=np.float32),
    )
    assert json.loads(json.dumps(report, ensure_ascii=False))["pockets"][0]["state"] == "CO_VAT_CAN_KIEM"
    assert report["pixel_counts"]["object_envelope"] == 256
