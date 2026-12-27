from copy import deepcopy
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.luồng_kiểm_tra import tạo_setup, kiểm_tra_theo_setup
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.chuẩn_bị_setup import chuẩn_bị_setup
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.tổng_kết_kiểm_tra import tổng_kết_kiểm_tra
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.đo_hiệu_năng import byte_mảng_giữ_lại
from src.ai_vision.các_mô_đun.điều_phối_kiểm_tra.phiên_kiểm_tra import PhiênKiểmTra
from src.ai_vision.các_mô_đun.điều_phối_kiểm_tra.ổn_định_ảnh import BộChờỔnĐịnh
from src.ai_vision.các_mô_đun.điều_phối_kiểm_tra.nhánh_ai import chạy_ai_quan_sát, chọn_vùng_ai, DựĐoánAI
from src.ai_vision.lưu_trữ.xuất_kiểm_tra import xuất_kiểm_tra


@pytest.fixture
def scene():
    policy = json.loads(Path("config/các_mô_đun/kiểm_tra_theo_setup.json").read_text(encoding="utf-8"))
    execution = json.loads(Path("config/các_mô_đun/điều_phối_kiểm_tra.json").read_text(encoding="utf-8"))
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
    return base, occupied, tạo_setup("A", [base], occupied, pockets, policy), execution


def test_modes_have_identical_verdicts_and_measurements(scene):
    _, frame, setup, _ = scene
    prepared = chuẩn_bị_setup(setup)
    before = kiểm_tra_theo_setup(setup, frame, "A")
    after = kiểm_tra_theo_setup(prepared.setup, frame, "A", "van_hanh", prepared)
    assert before.báo_cáo["tray_state"] == after.báo_cáo["tray_state"]
    for a, b in zip(before.báo_cáo["pockets"], after.báo_cáo["pockets"]):
        assert a["measurement"] == b["measurement"]
        assert a["criteria"] == b["criteria"]
        assert "reference_counts" in a["profiles"]["axes"]["rows"]
        assert "reference_counts" not in b["profiles"]["axes"]["rows"]
    assert after.ảnh_đã_bù is None and after.mask_thô is None
    assert after.báo_cáo["performance"]["retained_result_array_bytes"] < before.báo_cáo["performance"]["retained_result_array_bytes"]


def test_setup_snapshot_is_not_modified_by_callers(scene):
    _, frame, setup, _ = scene
    prepared = chuẩn_bị_setup(setup)
    first = prepared.lab_nền.copy()
    setup.nền.ảnh_nền[:] = 0
    setup.chính_sách["pocket"]["width_tolerance"] = 0.9
    assert np.array_equal(prepared.lab_nền, first)
    assert prepared.setup.chính_sách["pocket"]["width_tolerance"] == 0.1
    with pytest.raises(ValueError):
        prepared.setup.nền.ảnh_nền[:] = 0
    with pytest.raises(ValueError, match="exact setup"):
        kiểm_tra_theo_setup(setup, frame, "A", tài_nguyên=prepared)


def test_bad_image_stops_before_local_quality_objects_or_geometry(scene):
    _, frame, setup, _ = scene
    bad = (frame.astype(float) * 0.25).astype(np.uint8)
    report = kiểm_tra_theo_setup(setup, bad, "A", "van_hanh").báo_cáo
    assert report["tray_state"] == "CAN_XAC_NHAN_ANH"
    stages = report["performance"]["stage_ms"]
    assert not {"local_quality", "objects_assignment", "geometry_profiles"}.intersection(stages)
    assert all(row["state"] == "CAN_XAC_NHAN_ANH" for row in report["pockets"])


def test_empty_image_does_not_run_geometry(scene):
    base, _, setup, _ = scene
    report = kiểm_tra_theo_setup(setup, base, "A", "van_hanh").báo_cáo
    assert report["execution"]["geometry_calls"] == 0
    assert report["tray_state"] == "THIEU_VAT_THU_NGHIEM"


def test_request_runs_once_only_after_clear_and_settled(scene):
    _, frame, setup, execution = scene
    session = PhiênKiểmTra(setup, execution)
    assert session.nhận_ảnh(frame, 0, 0, "A")["state"] == "IDLE"
    session.yêu_cầu(1, 0.1)
    assert session.nhận_ảnh(frame, 1, 0.2, "A")["state"] == "CHO_VUNG_QUAN_SAT_THONG_THOANG"
    assert session.nhận_ảnh(frame, 2, 0.3, "A", True)["state"] == "CHO_ANH_ON_DINH"
    assert session.nhận_ảnh(frame, 3, 0.4, "A", True)["state"] == "CHO_ANH_ON_DINH"
    event = session.nhận_ảnh(frame, 4, 0.5, "A", True)
    assert event["state"] == "COMPLETED" and session.inspections == 1
    assert event["result"].báo_cáo["ai_shadow"]["status"] == "DISABLED"
    assert session.nhận_ảnh(frame, 5, 0.6, "A", True)["state"] == "IDLE"
    with pytest.raises(ValueError, match="increasing"):
        session.yêu_cầu(1, 0.7)


def test_timeout_without_frames_and_stale_frames_are_not_success(scene):
    _, frame, setup, execution = scene
    session = PhiênKiểmTra(setup, execution)
    session.yêu_cầu(1, 0)
    session.nhận_ảnh(frame, 1, 0.1, "A", True)
    with pytest.raises(ValueError, match="stale"):
        session.nhận_ảnh(frame, 1, 0.2, "A", True)
    event = session.kiểm_tra_hết_hạn(6)
    assert event["state"] == "CAN_XAC_NHAN_HET_THOI_GIAN" and not event["inspection_ran"]
    assert session.inspections == 0


def test_moving_frames_reset_stability_and_setup_ids_are_checked(scene):
    _, frame, setup, execution = scene
    gate = BộChờỔnĐịnh(execution["stability"])
    gate.cập_nhật(frame)
    gate.cập_nhật(frame)
    shifted = np.clip(frame.astype(float) + 30, 0, 255).astype(np.uint8)
    assert gate.cập_nhật(shifted)["consecutive_frames"] == 1
    session = PhiênKiểmTra(setup, execution)
    session.yêu_cầu(1, 0)
    with pytest.raises(ValueError, match="different setup"):
        session.nhận_ảnh(frame, 1, 0.1, "B", True)


class ContractOnlyAdapter:
    """Not a real model; verifies invocation and validation only."""
    model_id = "TEST_CONTRACT_ONLY_NOT_A_MODEL"

    def __init__(self, fail=False):
        self.calls = 0
        self.fail = fail

    def predict_batch(self, requests):
        self.calls += 1
        if self.fail:
            raise RuntimeError("test failure")
        assert all(not row.ảnh.flags.writeable for row in requests)
        return [DựĐoánAI(row.id_vùng, "fixture_label", 0.5) for row in requests]


@pytest.mark.parametrize("fail", [False, True])
def test_ai_shadow_never_overrides_verdict(scene, fail):
    _, frame, setup, execution = scene
    result = kiểm_tra_theo_setup(setup, frame, "A", "van_hanh")
    signature = deepcopy(result.báo_cáo)
    adapter = ContractOnlyAdapter(fail)
    policy = {**execution["ai_shadow"], "enabled": True}
    shadow = chạy_ai_quan_sát(result, setup.masks_hốc, policy, adapter)
    assert adapter.calls == 1
    assert shadow["status"] == ("ADAPTER_ERROR" if fail else "OBSERVED")
    assert not shadow["used_for_verdict"]
    assert result.báo_cáo == signature


def test_ai_skips_empty_and_bad_image_but_not_uncertain_regions(scene):
    base, frame, setup, execution = scene
    policy = {**execution["ai_shadow"], "enabled": True}
    adapter = ContractOnlyAdapter()
    empty = kiểm_tra_theo_setup(setup, base, "A", "van_hanh")
    assert chạy_ai_quan_sát(empty, setup.masks_hốc, policy, adapter)["status"] == "SKIPPED_NO_ELIGIBLE_REGION"
    bad = kiểm_tra_theo_setup(setup, (frame * 0.25).astype(np.uint8), "A", "van_hanh")
    assert chạy_ai_quan_sát(bad, setup.masks_hốc, policy, adapter)["status"] == "SKIPPED_BAD_IMAGE"
    assert adapter.calls == 0
    empty.báo_cáo["pockets"][0]["region_evidence"]["raw_inside_pixels"] = 2
    requests = chọn_vùng_ai(empty, setup.masks_hốc, 0.15)
    assert len(requests) == 1 and requests[0].lý_do == "SMALL_CHANGE_RECHECK"
    assert chạy_ai_quan_sát(empty, setup.masks_hốc, policy, None)["status"] == "NO_MODEL_CONFIGURED"


def test_ai_crop_includes_candidate_outside_pocket_and_clips_to_frame(scene):
    _, frame, setup, _ = scene
    result = kiểm_tra_theo_setup(setup, frame, "A", "van_hanh")
    row = result.báo_cáo["pockets"][0]
    result.báo_cáo["candidate_regions"][row["candidate_id"]] = [1, 1, 200, 230]
    request = chọn_vùng_ai(result, setup.masks_hốc, 0.2)[0]
    x, y, w, h = request.bbox_xywh
    assert x == y == 0 and w >= 201 and h >= 231
    assert w <= frame.shape[1] and h <= frame.shape[0]


def test_known_defect_is_visible_alongside_review():
    report = {"setup_complete": False, "pockets": [
        {"pocket_id": "a", "state": "SAI_VI_TRI_THU_NGHIEM"},
        {"pocket_id": "b", "state": "CAN_XAC_NHAN"}], "unassigned_candidates": []}
    tổng_kết_kiểm_tra(report)
    assert report["tray_state"] == "CO_LOI_VA_CAN_XAC_NHAN"
    assert report["summary"]["has_known_defect"] and report["summary"]["needs_review"]


def test_operational_export_has_no_images(scene, tmp_path):
    _, frame, setup, _ = scene
    result = kiểm_tra_theo_setup(setup, frame, "A", "van_hanh")
    metrics = xuất_kiểm_tra(result, setup.masks_hốc, tmp_path, "test")
    assert {p.name for p in tmp_path.iterdir()} == {"result.json"}
    assert metrics["image_bytes"] == 0
    assert json.loads((tmp_path / "result.json").read_text(encoding="utf8"))["execution"]["output_mode"] == "van_hanh"


def test_memory_counter_deduplicates_array_views():
    array = np.zeros((100, 100), np.uint8)
    assert byte_mảng_giữ_lại({"whole": array, "view": array[10:20], "again": array}) == array.nbytes


def test_diagnostic_export_and_stale_image_protection(scene, tmp_path):
    _, frame, setup, _ = scene
    diagnostic = kiểm_tra_theo_setup(setup, frame, "A", "chan_doan")
    metrics = xuất_kiểm_tra(diagnostic, setup.masks_hốc, tmp_path, "diagnostic")
    assert metrics["image_bytes"] > 0
    assert {"inspection.png", "core.png", "raw.png", "corrected.png", "valid.png", "result.json"} <= {p.name for p in tmp_path.iterdir()}
    operational = kiểm_tra_theo_setup(setup, frame, "A", "van_hanh")
    with pytest.raises(ValueError, match="stale diagnostic"):
        xuất_kiểm_tra(operational, setup.masks_hốc, tmp_path, "operational")


def test_invalid_ai_output_is_reported_without_promoting_a_pass(scene):
    _, frame, setup, execution = scene
    result = kiểm_tra_theo_setup(setup, frame, "A", "van_hanh")

    class InvalidAdapter:
        model_id = "TEST_INVALID_NOT_A_MODEL"

        def predict_batch(self, requests):
            return [DựĐoánAI(r.id_vùng, "anything", float("nan")) for r in requests]

    report = chạy_ai_quan_sát(result, setup.masks_hốc, {**execution["ai_shadow"], "enabled": True}, InvalidAdapter())
    assert report["status"] == "ADAPTER_ERROR"
    assert not report["used_for_verdict"]


def test_ai_does_not_receive_locally_unreliable_pocket(scene):
    _, frame, setup, execution = scene
    image = frame.copy()
    image[setup.masks_hốc["left"] > 0] = 255
    result = kiểm_tra_theo_setup(setup, image, "A", "van_hanh")
    assert result.báo_cáo["quality"]["đạt"]
    requests = chọn_vùng_ai(result, setup.masks_hốc, execution["ai_shadow"]["roi_padding_fraction"])
    assert "left" not in {r.id_vùng for r in requests}
    assert "right" in {r.id_vùng for r in requests}


def test_idle_frames_cannot_be_replayed_after_request(scene):
    _, frame, setup, execution = scene
    session = PhiênKiểmTra(setup, execution)
    session.nhận_ảnh(frame, 10, 0.0, "A")
    session.yêu_cầu(1, 0.1)
    with pytest.raises(ValueError, match="stale"):
        session.nhận_ảnh(frame, 10, 0.2, "A", True)
    assert session.nhận_ảnh(frame, 11, 0.3, "A", True)["settling"]["consecutive_frames"] == 1
