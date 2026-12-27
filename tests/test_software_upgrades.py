"""Software alternatives, safety contracts and calibration tools, without real hardware."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import threading

import cv2
import numpy as np
import pytest

from tests.test_vision_runtime_service import runtime_scene
from src.ai_vision.preprocessing.chuẩn_hóa_camera import BộKhửMéoCamera
from src.ai_vision.các_mô_đun.tách_nền_khay.căn_chỉnh_nền import BộCănChỉnhNền
from src.ai_vision.các_mô_đun.đăng_ký_góc_khay import tham_chiếu_bốn_góc
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.hiệu_chuẩn_dữ_liệu import phân_tích_bộ_dữ_liệu
from src.ai_vision.inspection.ai_phan_loai_onnx import BộPhânLoạiONNX
from src.ai_vision.các_mô_đun.điều_phối_kiểm_tra.nhánh_ai import YêuCầuAI
from src.system.hardware import modbus_controller as modbus
from src.system.thị_giác_vận_hành.dịch_vụ import DịchVụThịGiác
from src.system.thị_giác_vận_hành.tiến_trình_cách_ly import HàngĐợiCáchLy
from src.system.thị_giác_vận_hành.ngân_sách_bằng_chứng import NgânSáchBằngChứng
from src.system.thị_giác_vận_hành.sổ_yêu_cầu import SổYêuCầu


def test_per_pocket_setup_policy_does_not_mutate_global_defaults():
    from src.ai_vision.setup_runner import _pocket_policy
    from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.yêu_cầu_hốc import yêu_cầu_hốc

    original = {"pocket_requirements": {}}
    result = _pocket_policy(original, [{"id": "left", "mode": "MUST_BE_EMPTY"},
                                     {"id": "right", "mode": "OPTIONAL", "tool_id": "hammer"}])
    assert original == {"pocket_requirements": {}}
    rules = yêu_cầu_hốc({"left": None, "right": None}, {"right": object()}, result["pocket_requirements"])
    assert rules["left"]["setup_complete"] and rules["right"]["tool_id"] == "hammer"
    with pytest.raises(ValueError, match="Empty-only"):
        yêu_cầu_hốc({"left": None}, {"left": object()}, {"left": {"mode": "MUST_BE_EMPTY"}})
    with pytest.raises(ValueError, match="mode"):
        _pocket_policy(original, [{"id": "left", "mode": "guessed"}])


def test_missing_modbus_dependency_never_enables_silent_simulation(monkeypatch):
    monkeypatch.setattr(modbus, "HAS_PYMODBUS", False)
    controller = modbus.ModbusController(simulate=False)
    assert not controller.connect() and not controller.simulate
    assert controller.last_fault == "MODBUS_DEPENDENCY_MISSING"
    with pytest.raises(RuntimeError):
        controller.read_shelf_level()
    assert modbus.ModbusController(simulate=True).connect()


def test_modbus_connection_failure_does_not_select_a_fake_shelf(monkeypatch):
    class Disconnected:
        def __init__(self, **kwargs):
            pass
        def connect(self):
            raise OSError("test disconnected")
        def is_socket_open(self):
            return False
    monkeypatch.setattr(modbus, "HAS_PYMODBUS", True)
    monkeypatch.setattr(modbus, "ModbusTcpClient", Disconnected, raising=False)
    controller = modbus.ModbusController()
    assert not controller.connect() and not controller.simulate
    assert controller.get_telemetry_state()["shelf_level"] is None


def test_plc_write_responses_are_checked():
    class Response:
        def isError(self):
            return True
    with pytest.raises(RuntimeError):
        modbus.ModbusController._checked_write(Response())
    with pytest.raises(RuntimeError):
        modbus.ModbusController._checked_write(None)


def test_zero_distortion_keeps_pixels_and_corner_coordinates():
    model = {"resolution_wh": [120, 80], "camera_matrix": [[100, 0, 60], [0, 100, 40], [0, 0, 1]],
             "distortion_coefficients": [0, 0, 0, 0, 0]}
    normalizer = BộKhửMéoCamera(model)
    image = np.random.default_rng(25).integers(0, 255, (80, 120, 3), np.uint8)
    corners = np.float32([[10, 10], [110, 10], [110, 70], [10, 70]])
    corrected, points = normalizer.apply(image, corners)
    assert np.array_equal(corrected, image)
    assert np.allclose(points, corners)
    with pytest.raises(ValueError, match="resolution"):
        normalizer.apply(image[:40], corners)
    with pytest.raises(ValueError):
        BộKhửMéoCamera({**model, "distortion_coefficients": [float("nan")] * 5})


def test_phase_translation_is_explicit_and_retains_spatial_quality_score():
    base = cv2.GaussianBlur(np.random.default_rng(90).integers(20, 200, (240, 320, 3), np.uint8), (3, 3), 0)
    current = cv2.warpAffine(base, np.float32([[1, 0, 3], [0, 1, -2]]), (320, 240))
    result = BộCănChỉnhNền("PHASE_TRANSLATION_EXPERIMENTAL").căn_chỉnh(base, current)
    assert np.allclose(result.ma_trận_warp[:, 2], [3, -2], atol=0.3)
    assert result.tương_quan_ecc > 0.95
    assert result.phương_pháp == "PHASE_TRANSLATION_EXPERIMENTAL"
    with pytest.raises(ValueError):
        BộCănChỉnhNền("unknown")


@pytest.mark.parametrize("method", ["SIFT", "ORB"])
def test_reference_feature_cache_and_optional_orb_preserve_corners(method):
    source = cv2.GaussianBlur(np.random.default_rng(340).integers(0, 255, (360, 480, 3), np.uint8), (3, 3), 0)
    corners = np.float32([[40, 40], [440, 40], [440, 320], [40, 320]])
    first, metrics = tham_chiếu_bốn_góc(source, source.copy(), corners, method)
    second, cached = tham_chiếu_bốn_góc(source, source.copy(), corners, method)
    assert metrics["accepted"] and cached["accepted"] and cached["reference_feature_cache_hit"]
    assert np.allclose(first, corners, atol=1) and np.allclose(second, first, atol=1)


def _rows(origin="REAL_CAPTURE"):
    return [{"capture_id": f"c{n}", "session_id": "cal-session", "source_sha256": f"h{n}",
             "profile_revision": "rev", "pocket_id": "h1", "split": "calibration", "origin": origin,
             "label": "CORRECT", "measurable": True, "width_ratio": 1 + n * 0.001,
             "height_ratio": 1, "center_dx": 0, "center_dy": 0} for n in range(3)]


def test_repeatability_never_overwrites_policy_or_certifies_synthetic_data():
    limits = {"width_tolerance": 0.1, "height_tolerance": 0.1, "center_tolerance": 0.05}
    original = deepcopy(limits)
    result = phân_tích_bộ_dữ_liệu(_rows("SYNTHETIC"), limits)
    assert not result["production_ready"] and not result["policy_modified"]
    assert result["repeatability"][0]["status"] == "INSUFFICIENT_REAL_REPEATS"
    assert limits == original


def test_calibration_rejects_session_or_source_leakage():
    rows = _rows()
    evaluation = {**rows[0], "capture_id": "eval", "split": "evaluation"}
    with pytest.raises(ValueError, match="leakage"):
        phân_tích_bộ_dữ_liệu(rows + [evaluation], {"width_tolerance": 0.1, "height_tolerance": 0.1, "center_tolerance": 0.05})


def test_profile_camera_binding_and_old_revision_are_enforced(runtime_scene):
    service, folder, corners, source, _, _ = runtime_scene
    profile_path = folder / "setup_reference" / "setup.json"
    old, _ = service.cache.load(profile_path.parent, "Khay A")
    manifest = json.loads(profile_path.read_text(encoding="utf-8"))
    manifest["capture_context"] = {"camera_id": "camera-01", "frame_id": "F1"}
    profile_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="revision"):
        service.inspect(folder, "Khay A", source, corners, "s.png", profile_revision=old.revision, diagnostics="none")
    with pytest.raises(ValueError, match="Camera"):
        service.inspect(folder, "Khay A", source, corners, "s.png", diagnostics="none")
    with pytest.raises(ValueError, match="Frame"):
        service.inspect(folder, "Khay A", source, corners, "s.png", diagnostics="none", camera_id="camera-01")


def test_ai_missing_model_is_nonblocking_shadow_only(runtime_scene):
    service, folder, corners, source, _, _ = runtime_scene
    service.policy["ai_shadow"]["enabled"] = True
    payload = service.inspect(folder, "Khay A", source, corners, "s.png", diagnostics="none")
    service.ai_jobs.close()
    shadow = json.loads((folder / "inspections" / payload["inspection_id"] / "ai_shadow.json").read_text(encoding="utf-8"))
    assert shadow["status"] == "NO_MODEL_CONFIGURED" and not shadow["used_for_verdict"]
    assert not payload["report"]["operational_decision"]["authorized"]


def test_onnx_adapter_contract_with_fake_network_not_a_trained_model(tmp_path, monkeypatch):
    weights = tmp_path / "contract-only.onnx"
    weights.write_bytes(b"THIS IS A TEST DOUBLE, NOT A REAL ONNX MODEL")
    class Net:
        def setPreferableBackend(self, backend):
            pass
        def setPreferableTarget(self, target):
            pass
        def setInput(self, blob):
            self.count = blob.shape[0]
        def forward(self):
            return np.tile([2.0, 0.0], (self.count, 1))
    monkeypatch.setattr(cv2.dnn, "readNetFromONNX", lambda _: Net())
    settings = {"weights": weights.name, "sha256": hashlib.sha256(weights.read_bytes()).hexdigest(),
                "labels": ["tool", "other"], "input_size_wh": [32, 32], "scale": 1 / 255,
                "mean_bgr": [0, 0, 0], "swap_rb": True, "output_is_logits": True}
    adapter = BộPhânLoạiONNX(settings, tmp_path)
    frame = np.zeros((20, 20, 3), np.uint8)
    output = adapter.predict_batch([YêuCầuAI("r1", (0, 0, 20, 20), frame, "TEST")])
    assert output[0].nhãn == "tool" and 0 <= output[0].điểm <= 1
    with pytest.raises(ValueError, match="hash"):
        BộPhânLoạiONNX({**settings, "sha256": "wrong"}, tmp_path)


def test_evidence_quota_never_deletes_existing_files(tmp_path):
    journal = SổYêuCầu(tmp_path / "journal.sqlite3")
    sentinel = tmp_path / "keep.bin"
    sentinel.write_bytes(b"KEEP")
    budget = NgânSáchBằngChứng(journal, tmp_path, 1000000)
    budget.reserve("id1", 900000)
    with pytest.raises(ValueError, match="ngân sách"):
        budget.reserve("id2", 900000)
    assert sentinel.read_bytes() == b"KEEP"
    output = tmp_path / "id1"
    output.mkdir()
    (output / "data.bin").write_bytes(b"result")
    budget.finalize("id1", output)
    assert budget.metrics()["reserved_bytes"] == 0


def test_isolated_worker_computes_same_core_and_keeps_cache(runtime_scene):
    service, folder, corners, source, _, _ = runtime_scene
    policy = deepcopy(service.policy)
    policy["processing"]["backend"] = "isolated_process"
    policy["processing"]["deadline_seconds"] = 20
    isolated = DịchVụThịGiác(folder.parent, policy)
    try:
        first = isolated.inspect(folder, "Khay A", source, corners, "s.png", diagnostics="none")
        second = isolated.inspect(folder, "Khay A", source, corners, "s.png", diagnostics="none")
        assert first["report"]["tray_state"] == second["report"]["tray_state"]
        assert second["report"]["trace"]["cache_hit"]
        assert second["report"]["trace"]["worker_cache"]["hits"] >= 1
    finally:
        isolated.close()


def _blocked_worker(connection, root, policy):
    connection.recv()
    threading.Event().wait(30)


def test_isolated_native_job_can_be_terminated_without_accepting_late_result(tmp_path):
    queue = HàngĐợiCáchLy(tmp_path, {}, max_pending=1, worker_target=_blocked_worker)
    try:
        future = queue.submit(None)
        # Parent creates current_job before sending; wait on an event-free bounded future result.
        with pytest.raises(TimeoutError):
            future.result(timeout=0.3)
        queue.cancel_job(future)
        with pytest.raises(RuntimeError):
            future.result(timeout=5)
        assert not queue.metrics()["process_alive"]
    finally:
        queue.close()
