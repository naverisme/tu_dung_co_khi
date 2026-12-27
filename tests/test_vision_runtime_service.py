"""Deterministic software-only runtime checks; all persistence is in tmp_path."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import threading

import cv2
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient

from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.luồng_kiểm_tra import tạo_setup, kiểm_tra_theo_setup
from src.ai_vision.lưu_trữ.hồ_sơ_setup import lưu_setup
from src.system.thị_giác_vận_hành.dịch_vụ import DịchVụThịGiác, HếtHạnXửLý
from src.system.thị_giác_vận_hành.hàng_đợi import HàngĐợiGiớiHạn, HàngĐợiĐầy
from src.system.thị_giác_vận_hành.kho_profile import KhoProfile
from src.system.thị_giác_vận_hành.sổ_yêu_cầu import SổYêuCầu, XungĐộtYêuCầu
from src.system.thị_giác_vận_hành.ảnh_tạm import KhoẢnhTạm
from src.system.thị_giác_vận_hành.liên_động import PhiênLiênĐộng
from src.system.thị_giác_vận_hành.nghiệp_vụ import đối_soát_giao_dịch


@pytest.fixture
def runtime_scene(tmp_path):
    policy = json.loads(Path("config/các_mô_đun/kiểm_tra_theo_setup.json").read_text(encoding="utf-8"))
    settings = json.loads(Path("config/các_mô_đun/vận_hành_thị_giác.json").read_text(encoding="utf-8"))
    rng = np.random.default_rng(2207)
    base = cv2.GaussianBlur(rng.integers(40, 180, (240, 360, 3), np.uint8), (3, 3), 0)
    mask = np.zeros(base.shape[:2], np.uint8)
    mask[35:215, 110:240] = 255
    base[mask > 0] = (140, 70, 20)
    full = base.copy()
    full[55:195, 155:190] = (30, 80, 230)
    setup = tạo_setup("Khay A", [base], full, {"hoc_1": mask}, policy)
    folder = tmp_path / ("a" * 32)
    lưu_setup(setup, folder / "setup_reference")
    corners = np.float32([[0, 0], [359, 0], [359, 239], [0, 239]])
    encoded = cv2.imencode(".png", full)[1].tobytes()
    report = {"setup_id": "Khay A", "setup_accepted": True,
              "source_hashes": {"occupied_full": hashlib.sha256(encoded).hexdigest()},
              "tray_corners_raw_tl_tr_br_bl": {"occupied": corners.tolist()}}
    (folder / "result.json").write_text(json.dumps(report), encoding="utf-8")
    service = DịchVụThịGiác(tmp_path, settings)
    yield service, folder, corners, encoded, setup, base
    service.close()


def test_cache_reuses_snapshot_and_rejects_changed_revision(runtime_scene):
    service, folder, _, _, _, _ = runtime_scene
    first, hit = service.cache.load(folder / "setup_reference", "Khay A")
    assert not hit
    second, hit = service.cache.load(folder / "setup_reference", "khay a", first.revision)
    assert hit and first is second
    assert not first.prepared.local_rings["hoc_1"].flags.writeable
    with pytest.raises(ValueError, match="revision"):
        service.cache.load(folder / "setup_reference", "Khay A", "wrong")
    arrays = folder / "setup_reference" / "setup_arrays.npz"
    arrays.write_bytes(arrays.read_bytes() + b"corrupt")
    with pytest.raises(ValueError, match="corrupted"):
        service.cache.load(folder / "setup_reference", "Khay A")


def test_profile_cache_has_entry_and_memory_limits(runtime_scene):
    _, folder, _, _, _, _ = runtime_scene
    cache = KhoProfile(max_profiles=1, max_bytes=1)
    _, first = cache.load(folder / "setup_reference", "Khay A")
    _, second = cache.load(folder / "setup_reference", "Khay A")
    assert not first and not second and cache.metrics()["profiles"] == 0


def test_shared_service_preserves_numerical_result_and_source(runtime_scene):
    service, folder, corners, source, setup, _ = runtime_scene
    payload = service.inspect(folder, "Khay A", source, corners, "source.png", "request-1", diagnostics="none")
    direct = kiểm_tra_theo_setup(setup, cv2.imdecode(np.frombuffer(source, np.uint8), 1), "Khay A", "van_hanh")
    assert payload["report"]["tray_state"] == direct.báo_cáo["tray_state"]
    assert payload["report"]["pockets"][0]["measurement"] == direct.báo_cáo["pockets"][0]["measurement"]
    assert payload["report"]["operational_decision"]["authorized"] is False
    output = folder / "inspections" / payload["inspection_id"]
    assert (output / "source_image.bin").read_bytes() == source
    assert not list(output.glob("*.png"))
    assert json.loads((output / "diagnostics.json").read_text())["status"] == "DISABLED"
    again = service.inspect(folder, "Khay A", source, corners, "source.png", "request-1", diagnostics="none")
    assert again["idempotent_replay"] and again["inspection_id"] == payload["inspection_id"]
    assert len(list((folder / "inspections").iterdir())) == 1
    with pytest.raises(XungĐộtYêuCầu):
        service.inspect(folder, "Khay A", source, corners + 1, "source.png", "request-1", diagnostics="none")


def test_automatic_exact_reference_is_not_independent_validation(runtime_scene):
    service, folder, _, source, _, _ = runtime_scene
    result = service.inspect(folder, "Khay A", source, None, "source.png", diagnostics="none")
    assert result["report"]["registration"]["setup_replay"]
    assert result["report"]["production_ready"] is False


def test_background_renderer_does_not_delay_or_modify_result(runtime_scene, monkeypatch):
    service, folder, corners, source, _, _ = runtime_scene
    entered, release = threading.Event(), threading.Event()

    def renderer(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        raise ValueError("simulated render failure")

    monkeypatch.setattr("src.system.thị_giác_vận_hành.xuất_ảnh.xuất_chẩn_đoán", renderer)
    try:
        payload = service.inspect(folder, "Khay A", source, corners, "source.png")
        assert entered.wait(1)
        output = folder / "inspections" / payload["inspection_id"]
        signature = (output / "result.json").read_bytes()
        assert json.loads((output / "diagnostics.json").read_text())["status"] == "PENDING"
    finally:
        release.set()
        service.diagnostics.close()
    assert (output / "result.json").read_bytes() == signature
    assert json.loads((output / "diagnostics.json").read_text())["status"] == "FAILED"


def test_full_diagnostics_are_derived_from_the_same_inspection(runtime_scene):
    service, folder, corners, source, _, _ = runtime_scene
    payload = service.inspect(folder, "Khay A", source, corners, "source.png")
    service.diagnostics.close()
    status = json.loads((folder / "inspections" / payload["inspection_id"] / "diagnostics.json").read_text(encoding="utf-8"))
    assert status["status"] == "COMPLETED", status
    assert len(status["images"]) >= 24
    assert all("a" * 32 in item["url"] for item in status["images"])


def test_deadline_does_not_release_running_job_or_publish_late_result(runtime_scene, monkeypatch):
    service, folder, corners, source, _, _ = runtime_scene
    service.policy["processing"]["deadline_seconds"] = 0.05
    entered, release = threading.Event(), threading.Event()

    def blocked(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return {}, None

    monkeypatch.setattr(service, "_compute", blocked)
    try:
        with pytest.raises(HếtHạnXửLý):
            service.inspect(folder, "Khay A", source, corners, "source.png", "timeout")
        assert entered.is_set() and service.processing.metrics()["pending_jobs"] == 1
        assert not (folder / "inspections").exists()
        assert service.journal.summary()["TIMED_OUT"] == 1
    finally:
        release.set()


def test_bounded_queue_never_silently_accepts_overload():
    queue = HàngĐợiGiớiHạn(1, 1, 10)
    release = threading.Event()
    try:
        queue.submit(lambda **_: release.wait(5), retained_bytes=10)
        with pytest.raises(HàngĐợiĐầy):
            queue.submit(lambda **_: None)
        assert queue.metrics()["retained_job_bytes"] == 10
    finally:
        release.set()
        queue.close()
    assert queue.metrics()["pending_jobs"] == 0


def test_profile_claim_is_unique_across_journal_instances(tmp_path):
    a, b = SổYêuCầu(tmp_path / "journal.sqlite3"), SổYêuCầu(tmp_path / "journal.sqlite3")
    a.claim_profile("khay a", "owner-a")
    with pytest.raises(XungĐộtYêuCầu):
        b.claim_profile("khay a", "owner-b")
    a.finish_profile("khay a", "wrong-owner", False)
    with pytest.raises(XungĐộtYêuCầu):
        b.claim_profile("khay a", "owner-b")
    a.finish_profile("khay a", "owner-a", False)
    b.claim_profile("khay a", "owner-b")
    b.finish_profile("khay a", "owner-b", True)
    with pytest.raises(XungĐộtYêuCầu):
        a.claim_profile("khay a", "owner-a")


def test_upload_cache_expires_and_binds_tray():
    cache = KhoẢnhTạm(max_bytes=4)
    first = cache.put(b"1234", "a.png", "run-a", "Khay A")
    with pytest.raises(ValueError, match="profile"):
        cache.get(first, "run-b", "Khay A")
    second = cache.put(b"5678", "b.png", "run-a", "Khay A")
    with pytest.raises(ValueError, match="hết hạn"):
        cache.get(first, "run-a", "Khay A")
    assert cache.get(second, "run-a", "khay a")[0] == b"5678"


def test_ui_and_operation_routes_use_the_same_runtime(runtime_scene, monkeypatch):
    from src.system.app import vision_setup_routes as routes
    service, folder, corners, source, _, _ = runtime_scene
    monkeypatch.setattr(routes, "RUNS_DIR", folder.parent)
    monkeypatch.setattr(routes, "get_runtime_service", lambda: service)
    app = FastAPI()
    app.include_router(routes.router)
    app.include_router(routes.operation_router)
    app.mount("/vision-setup-runs", StaticFiles(directory=folder.parent))
    client = TestClient(app)
    token = service.inputs.put(source, "source.png", folder.name, "Khay A")
    data = {"run_id": folder.name, "tray_id": "Khay A", "input_token": token,
            "corners_json": json.dumps(corners.tolist()), "diagnostics": "none", "request_id": "same-request"}
    ui = client.post("/api/vision-setup/inspect", data=data)
    operation = client.post("/api/operation/inspect-profile", data=data)
    assert ui.status_code == operation.status_code == 200
    assert ui.json()["inspection_id"] == operation.json()["inspection_id"]
    assert operation.json()["idempotent_replay"]
    assert client.get(ui.json()["result_url"]).status_code == 200


def test_sequence_watchdog_cannot_publish_experimental_or_stale_results():
    session = PhiênLiênĐộng(2)
    session.heartbeat(0)
    session.request(1, 0)
    assert session.publish(1, {"production_ready": False, "authorized": True}, 0.5)["authorized"] is False
    with pytest.raises(ValueError):
        session.acknowledge(1, 0.6)
    assert session.publish(1, {"production_ready": True, "authorized": True}, 0.7)["state"] == "WAIT_ACK"
    assert session.acknowledge(1, 0.8)["state"] == "ACKNOWLEDGED"
    with pytest.raises(ValueError):
        session.request(1, 0.9)
    assert session.expire(3)["state"] == "WATCHDOG_EXPIRED"


def test_transaction_intent_does_not_treat_borrowed_slot_as_error(runtime_scene):
    service, folder, corners, source, _, base = runtime_scene
    before = service.inspect(folder, "Khay A", source, corners, "full.png", diagnostics="none")["report"]
    empty = cv2.imencode(".png", base)[1].tobytes()
    after = service.inspect(folder, "Khay A", empty, corners, "empty.png", diagnostics="none")["report"]
    result = đối_soát_giao_dịch(before, after, "BORROW", "hoc_1")
    assert result["observed_expected_transition"]
    assert not result["transaction_applied"] and not result["plc_written"]
    changed = deepcopy(after)
    changed["profile_revision"] = "different"
    with pytest.raises(ValueError):
        đối_soát_giao_dịch(before, changed, "BORROW", "hoc_1")
