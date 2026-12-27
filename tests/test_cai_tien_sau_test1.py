from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from src.ai_vision.các_mô_đun.tách_nền_khay.bù_ánh_sáng import bù_ánh_sáng
from src.ai_vision.các_mô_đun.tách_nền_khay.chênh_lệch_cố_định import tạo_mẫu_nền_cố_định, tách_theo_nền_cố_định
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.ánh_sáng_từng_hốc import kiểm_tra_ánh_sáng_hốc
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup import ánh_sáng_từng_hốc
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.bằng_chứng_vùng import đo_bằng_chứng_vùng
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.dung_sai_ba_vùng import phân_loại_sai_lệch
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.đo_độ_lặp_lại import đo_độ_lặp_lại
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.yêu_cầu_hốc import yêu_cầu_hốc
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.luồng_kiểm_tra import tạo_setup, kiểm_tra_theo_setup
from src.ai_vision.các_mô_đun.trích_xuất_hình_học.phân_bố_pixel import so_sánh_phân_bố
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.căn_chỉnh_cục_bộ import đo_căn_chỉnh_cục_bộ
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.đánh_giá_hốc import đánh_giá_hốc
from src.ai_vision.các_mô_đun.tách_nền_khay import BộPhátHiệnVậtToànKhay


@pytest.fixture
def policy():
    return json.loads(Path("config/các_mô_đun/kiểm_tra_theo_setup.json").read_text(encoding="utf-8"))


@pytest.fixture
def scene(policy):
    rng = np.random.default_rng(18)
    base = cv2.GaussianBlur(rng.integers(40, 180, (240, 360, 3), np.uint8), (3, 3), 0)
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
    return base, occupied, pockets, tạo_setup("A", [base], occupied, pockets, policy)


def test_affine_recovers_light_gain_without_using_object_pixels(policy):
    rng = np.random.default_rng(12)
    base = np.full((120, 160, 3), 128, np.float32)
    base[..., 0] = rng.uniform(40, 200, (120, 160))
    current = base.copy()
    current[..., 0] = (base[..., 0] - 12) / 1.25
    stable = np.ones(base.shape[:2], bool)
    stable[30:100, 50:110] = False
    current[~stable] = (230, 90, 160)
    corrected, report = bù_ánh_sáng(base, current, stable, policy["illumination"])
    legacy, _ = bù_ánh_sáng(base, current, stable)
    assert not report["reasons"]
    assert report["gain_l"] == pytest.approx(1.25, abs=0.001)
    assert np.mean(np.abs(corrected[stable] - base[stable])) < 0.001
    assert np.mean(np.abs(legacy[stable] - base[stable])) > 1
    assert np.mean(np.abs(corrected[~stable] - base[~stable])) > 20


def test_extreme_correction_and_flat_background_are_not_trusted(policy):
    base = np.full((100, 100, 3), 128, np.float32)
    stable = np.ones((100, 100), bool)
    _, report = bù_ánh_sáng(base, base, stable, policy["illumination"])
    assert "INSUFFICIENT_PHOTOMETRIC_RANGE" in report["reasons"]
    base[..., 0] = np.linspace(40, 200, 100)[None, :]
    current = base.copy()
    current[..., 0] *= 0.3
    _, report = bù_ánh_sáng(base, current, stable, policy["illumination"])
    assert "EXCESSIVE_PHOTOMETRIC_GAIN" in report["reasons"]


def test_local_shadow_is_reported_without_erasing_change(scene, policy):
    base, _, pockets, setup = scene
    current = base.copy()
    current[:, :150] = (current[:, :150].astype(float) * 0.4).astype(np.uint8)
    # Isolate local gate from the global fitter: no adaptive ROI normalization.
    delta = tách_theo_nền_cố_định(setup.nền, current)
    local = kiểm_tra_ánh_sáng_hốc(setup.nền, current, delta, np.full(base.shape[:2], 255, np.uint8), pockets, policy["illumination"])
    assert "LOCAL_BACKGROUND_INCONSISTENT" in local["left"]["lý_do"]
    assert local["right"]["đạt"]
    assert np.count_nonzero(delta.mask[pockets["left"] > 0]) > 0


def test_low_texture_local_shift_is_warning_when_background_is_unchanged(scene, policy, monkeypatch):
    base, _, pockets, setup = scene
    delta = tách_theo_nền_cố_định(setup.nền, base)
    monkeypatch.setattr(ánh_sáng_từng_hốc, "đo_căn_chỉnh_cục_bộ",
                        lambda *args: {"reasons": ["LOCAL_ALIGNMENT_UNCERTAIN"], "supported_patches": 0})
    local = kiểm_tra_ánh_sáng_hốc(setup.nền, base, delta,
                                 np.full(base.shape[:2], 255, np.uint8), pockets, policy["illumination"])
    assert all(row["đạt"] for row in local.values())
    assert all("LOCAL_ALIGNMENT_UNCERTAIN" in row["cảnh_báo"] for row in local.values())


@pytest.mark.parametrize("blur_kind", ["defocus", "motion"])
def test_soft_focus_is_checked_against_reference_edges(scene, blur_kind):
    _, occupied, _, setup = scene
    if blur_kind == "defocus":
        blurred = cv2.GaussianBlur(occupied, (7, 7), 1.5)
    else:
        kernel = np.zeros((7, 7), np.float32)
        kernel[3, :] = 1.0 / 7
        blurred = cv2.filter2D(occupied, -1, kernel)
    report = kiểm_tra_theo_setup(setup, blurred, "A").báo_cáo
    assert "BLUR_OR_NO_TEXTURE" in report["quality"]["lý_do"]
    assert report["quality"]["số_đo"]["edge_retention_ratio"] is not None


def test_mild_focus_loss_requests_review_without_claiming_hard_failure(scene):
    _, occupied, _, setup = scene
    slightly_blurred = cv2.GaussianBlur(occupied, (3, 3), 0.8)
    report = kiểm_tra_theo_setup(setup, slightly_blurred, "A").báo_cáo
    assert "FOCUS_POSSIBLY_SOFT" in report["quality"]["cảnh_báo"]
    assert report["summary"]["needs_review"]


def test_glare_blocks_only_affected_pocket_before_occupancy(scene):
    _, occupied, pockets, setup = scene
    image = occupied.copy()
    image[pockets["left"] > 0] = 255
    report = kiểm_tra_theo_setup(setup, image, "A").báo_cáo
    assert report["quality"]["đạt"]
    assert report["pockets"][0]["state"] == "CAN_XAC_NHAN_ANH"
    assert "POCKET_OVEREXPOSED" in report["pockets"][0]["reasons"]
    assert report["pockets"][1]["state"] == "DAT_DO_PHU_THU_NGHIEM"


def test_edge_evidence_never_deletes_small_change(policy):
    pocket = np.zeros((100, 100), np.uint8)
    pocket[20:80, 20:80] = 255
    change = np.zeros_like(pocket)
    change[30:70, 20:22] = 255
    before = change.copy()
    result = đo_bằng_chứng_vùng(change, change, pocket, policy["evidence"])
    assert result["edge_dominated"]
    assert result["dense_inside_pixels"] == 80
    assert np.array_equal(change, before)


def test_profiles_detect_same_extent_but_different_distribution():
    a = np.zeros((100, 120), np.uint8)
    a[20:80, 30:90] = 255
    b = a.copy()
    b[25:75, 35:85] = 0
    assert cv2.boundingRect(a) == cv2.boundingRect(b)
    assert so_sánh_phân_bố(a, b)["maximum_distance"] > 0.25
    moved = np.zeros_like(a)
    moved[25:85, 40:100] = 255
    assert so_sánh_phân_bố(a, moved)["maximum_distance"] < 1e-9


@pytest.mark.parametrize("error,expected", [(0.07, "DAT"), (0.095, "CAN_XAC_NHAN"), (0.11, "CAN_XAC_NHAN"), (0.13, "KHONG_DAT")])
def test_guard_band_has_three_states(error, expected):
    assert phân_loại_sai_lệch(error, 0.10, 0.02) == expected


def test_optional_empty_and_missing_reference_are_distinct(scene):
    base, occupied, pockets, setup = scene
    image = occupied.copy()
    image[pockets["right"] > 0] = base[pockets["right"] > 0]
    policy = deepcopy(setup.chính_sách)
    policy["pocket_requirements"] = {"right": {"mode": "OPTIONAL", "tool_id": "B"}}
    optional = replace(setup, chính_sách=policy)
    report = kiểm_tra_theo_setup(optional, image, "A").báo_cáo
    assert report["pockets"][1]["occupancy_requirement"] == "TRONG_DUOC_PHEP"
    assert report["tray_state"] == "DAT_CAC_HOC_DA_DANG_KY_THU_NGHIEM"
    incomplete = replace(optional, mẫu_vật={"left": setup.mẫu_vật["left"]})
    report = kiểm_tra_theo_setup(incomplete, image, "A").báo_cáo
    assert not report["setup_complete"]
    assert report["tray_state"] == "CHUA_HOAN_TAT_SETUP"


def test_invalid_or_conflicting_pocket_requirements_are_rejected():
    with pytest.raises(ValueError, match="unknown"):
        yêu_cầu_hốc({"a": None}, {}, {"b": {"mode": "REQUIRED"}})
    with pytest.raises(ValueError, match="occupied"):
        yêu_cầu_hốc({"a": None}, {"a": None}, {"a": {"mode": "MUST_BE_EMPTY"}})


def test_repeatability_does_not_invent_acceptance_limits():
    rows = [{"setup_id": "A", "pocket_id": "left", "capture_id": str(i), "label": "CORRECT",
             "width_ratio": 1 + i * 0.01, "height_ratio": 1, "center_dx": 0, "center_dy": 0, "angle_delta": 0}
            for i in range(3)]
    report = đo_độ_lặp_lại(rows, "SYNTHETIC")
    assert not report["acceptance_limits_modified"] and not report["production_verified"]
    with pytest.raises(ValueError, match="three"):
        đo_độ_lặp_lại(rows[:1], "SYNTHETIC")
    rows[1]["capture_id"] = rows[0]["capture_id"]
    with pytest.raises(ValueError, match="Duplicate"):
        đo_độ_lặp_lại(rows, "SYNTHETIC")


def test_new_pipeline_preserves_frozen_thresholds_and_has_independent_criteria(scene):
    _, occupied, _, setup = scene
    original = setup.nền.ngưỡng.copy()
    shifted_brightness = np.clip(occupied.astype(float) * 0.9, 0, 255).astype(np.uint8)
    report = kiểm_tra_theo_setup(setup, shifted_brightness, "A").báo_cáo
    assert report["quality"]["đạt"]
    assert all(row["state"] == "DAT_DO_PHU_THU_NGHIEM" for row in report["pockets"])
    assert report["pockets"][0]["criteria"]["identity"] == "CHUA_NHAN_DANG_LOAI_VAT"
    assert np.array_equal(setup.nền.ngưỡng, original)


def test_position_failure_is_not_hidden_by_rotation_uncertainty(scene, policy):
    _, occupied, pockets, setup = scene
    reference = setup.mẫu_vật["left"]
    candidate = BộPhátHiệnVậtToànKhay().phát_hiện(reference.mask_lõi, pockets).các_vật[0]
    transform = cv2.getRotationMatrix2D((80, 120), 18, 1)
    transform[0, 2] += 35
    core = cv2.warpAffine(reference.mask_lõi, transform, (360, 240), flags=cv2.INTER_NEAREST)
    result = đánh_giá_hốc(reference, replace(candidate, mask_lõi=core), pockets["left"],
                         occupied, policy["pocket"], policy["decision"])
    assert result["criteria"]["position"] == "KHONG_DAT"
    assert result["criteria"]["coverage_size"] == "CAN_XAC_NHAN"
    assert result["state"] == "SAI_VI_TRI_THU_NGHIEM"


def test_tiny_fragment_cannot_establish_whole_tool_pose(scene, policy):
    _, occupied, pockets, setup = scene
    reference = setup.mẫu_vật["left"]
    candidate = BộPhátHiệnVậtToànKhay().phát_hiện(reference.mask_lõi, pockets).các_vật[0]
    fragment = np.zeros_like(reference.mask_lõi)
    fragment[170:185, 110:120] = 255
    result = đánh_giá_hốc(reference, replace(candidate, mask_lõi=fragment), pockets["left"],
                         occupied, policy["pocket"], policy["decision"])
    assert result["criteria"]["position"] == "CAN_XAC_NHAN"
    assert result["criteria"]["orientation"] == "CAN_XAC_NHAN"
    assert result["state"] != "DAT_DO_PHU_THU_NGHIEM"


def test_local_translation_gate_does_not_move_objects(scene, policy):
    base, _, pockets, setup = scene
    mask = pockets["left"]
    ring = (cv2.dilate(mask, np.ones((25, 25), np.uint8)) > 0) & (setup.nền.mask_ổn_định > 0)
    shifted = cv2.warpAffine(base, np.float32([[1, 0, 9], [0, 1, 0]]), (360, 240))
    before = shifted.copy()
    result = đo_căn_chỉnh_cục_bộ(base, shifted, ring, mask, policy["illumination"])
    assert result["reasons"]
    assert result["transform_applied"] is False
    assert np.array_equal(before, shifted)


def test_fast_local_search_retains_small_translation_estimate(policy):
    rng = np.random.default_rng(405)
    base = rng.integers(35, 210, (500, 500, 3), dtype=np.uint8)
    pocket = np.zeros((500, 500), np.uint8)
    pocket[120:370, 120:370] = 255
    ring = (cv2.dilate(pocket, np.ones((45, 45), np.uint8)) > 0) & (pocket == 0)
    shifted = cv2.warpAffine(base, np.float32([[1, 0, 3], [0, 1, -2]]), (500, 500))
    result = đo_căn_chỉnh_cục_bộ(base, shifted, ring, pocket, policy["illumination"])
    assert len(result["patches"]) >= 2
    assert all((patch["dx"], patch["dy"]) == (3, -2) for patch in result["patches"])


def test_empty_only_pocket_rejects_changed_candidate(scene):
    _, occupied, _, setup = scene
    policy = deepcopy(setup.chính_sách)
    policy["pocket_requirements"] = {"right": {"mode": "MUST_BE_EMPTY"}}
    changed = replace(setup, chính_sách=policy, mẫu_vật={"left": setup.mẫu_vật["left"]}, mã_ảnh_setup_có_vật="not_this_frame")
    result = kiểm_tra_theo_setup(changed, occupied, "A").báo_cáo
    assert result["pockets"][1]["state"] == "SAI_YEU_CAU_TRONG_THU_NGHIEM"
