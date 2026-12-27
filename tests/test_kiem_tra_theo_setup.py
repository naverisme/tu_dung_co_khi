from dataclasses import replace
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.luồng_kiểm_tra import tạo_setup, kiểm_tra_theo_setup
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.đánh_giá_hốc import đánh_giá_hốc
from src.ai_vision.các_mô_đun.tách_nền_khay import BộPhátHiệnVậtToànKhay
from src.ai_vision.các_mô_đun.tách_nền_khay.chênh_lệch_cố_định import tạo_mẫu_nền_cố_định, tách_theo_nền_cố_định
from src.ai_vision.lưu_trữ.hồ_sơ_setup import lưu_setup, đọc_setup


@pytest.fixture
def fixture_setup():
    policy = json.loads(Path("config/các_mô_đun/kiểm_tra_theo_setup.json").read_text(encoding="utf-8"))
    random = np.random.default_rng(18)
    base = cv2.GaussianBlur(random.integers(40, 180, (240, 360, 3), np.uint8), (3, 3), 0)
    left = np.zeros(base.shape[:2], np.uint8)
    right = np.zeros_like(left)
    left[30:210, 30:130] = 255
    right[50:205, 225:325] = 255
    pockets = {"left": left, "right": right}
    for mask in pockets.values():
        base[mask > 0] = (140, 70, 20)
    occupied = base.copy()
    occupied[45:195, 60:100] = (30, 80, 230)
    occupied[65:185, 250:285] = (50, 210, 80)
    return base, occupied, pockets, policy, tạo_setup("session_A", [base], occupied, pockets, policy)


def test_fixed_threshold_is_independent_of_other_pocket_occupancy():
    base = np.full((100, 180, 3), 90, np.uint8)
    stable = np.zeros(base.shape[:2], np.uint8)
    stable[:, :20] = 255
    model = tạo_mẫu_nền_cố_định([base], stable, 30)
    a = base.copy()
    a[20:80, 40:65] = (30, 80, 170)
    b = a.copy()
    b[:, 90:] = (20, 20, 240)
    before = model.ngưỡng.copy()
    da, db = tách_theo_nền_cố_định(model, a), tách_theo_nền_cố_định(model, b)
    assert np.array_equal(da.mask[:, :90], db.mask[:, :90])
    assert np.count_nonzero(da.mask) > 0
    assert np.array_equal(before, model.ngưỡng)


def test_same_pocket_reference_and_setup_replay_are_explicit(fixture_setup):
    base, occupied, pockets, policy, setup = fixture_setup
    assert setup.mẫu_vật["left"].số_đo.phủ_dọc != setup.mẫu_vật["right"].số_đo.phủ_dọc
    replay = kiểm_tra_theo_setup(setup, occupied, "session_A")
    assert replay.báo_cáo["setup_replay"]
    assert all(row["state"] == "TU_SO_SETUP_KHONG_PHAI_KIEM_CHUNG" for row in replay.báo_cáo["pockets"])
    changed = occupied.copy()
    changed[pockets["right"] > 0] = base[pockets["right"] > 0]
    result = kiểm_tra_theo_setup(setup, changed, "session_A")
    states = {row["pocket_id"]: row["state"] for row in result.báo_cáo["pockets"]}
    assert states == {"left": "DAT_DO_PHU_THU_NGHIEM", "right": "TRONG"}
    assert result.báo_cáo["tray_state"] == "THIEU_VAT_THU_NGHIEM"
    assert result.báo_cáo["production_ready"] is False
    with pytest.raises(ValueError, match="identity mismatch"):
        kiểm_tra_theo_setup(setup, occupied, "session_B")


@pytest.mark.parametrize("kind", ["blur", "lighting"])
def test_poor_quality_never_returns_empty_or_pass(fixture_setup, kind):
    _, occupied, _, _, setup = fixture_setup
    bad = (cv2.GaussianBlur(occupied, (15, 15), 4) if kind == "blur"
           else np.clip(occupied.astype(np.int16) + 70, 0, 255).astype(np.uint8))
    result = kiểm_tra_theo_setup(setup, bad, "session_A")
    assert not result.báo_cáo["quality"]["đạt"]
    assert all(row["state"] == "CAN_XAC_NHAN_ANH" for row in result.báo_cáo["pockets"])


def test_rotated_object_is_reviewed_before_size_verdict(fixture_setup):
    _, occupied, pockets, policy, setup = fixture_setup
    reference = setup.mẫu_vật["left"]
    candidate = BộPhátHiệnVậtToànKhay().phát_hiện(reference.mask_lõi, pockets).các_vật[0]
    ys, xs = np.nonzero(reference.mask_lõi)
    rotation = cv2.getRotationMatrix2D((float(xs.mean()), float(ys.mean())), 18, 1)
    rotated = cv2.warpAffine(reference.mask_lõi, rotation, (360, 240), flags=cv2.INTER_NEAREST)
    result = đánh_giá_hốc(reference, replace(candidate, mask_lõi=rotated), pockets["left"], occupied, policy["pocket"])
    assert result["state"] == "CAN_XAC_NHAN"
    assert "ROTATED_OBJECT_SIZE_UNCERTAIN" in result["reasons"]


def test_setup_persistence_round_trip_and_corruption_detection(fixture_setup, tmp_path):
    _, occupied, _, _, setup = fixture_setup
    lưu_setup(setup, tmp_path)
    loaded = đọc_setup(tmp_path)
    before = loaded.nền.ngưỡng.copy()
    result = kiểm_tra_theo_setup(loaded, occupied, loaded.id_setup)
    assert result.báo_cáo["setup_replay"]
    assert np.array_equal(before, loaded.nền.ngưỡng)
    arrays_path = tmp_path / "setup_arrays.npz"
    arrays_path.write_bytes(arrays_path.read_bytes() + b"tampered")
    with pytest.raises(ValueError, match="corrupted"):
        đọc_setup(tmp_path)
