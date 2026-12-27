"""Core observation must not wait for evidence persistence or detailed rendering."""

import json
from pathlib import Path
import subprocess
import sys
import threading
from time import monotonic
from html.parser import HTMLParser

import cv2
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from tests.test_vision_runtime_service import runtime_scene
from src.system.thị_giác_vận_hành.hàng_đợi import HàngĐợiĐầy
from src.system.thị_giác_vận_hành.sổ_yêu_cầu import XungĐộtYêuCầu


def wait_for(check):
    limit = monotonic() + 5
    while monotonic() < limit:
        result = check()
        if result:
            return result
        threading.Event().wait(0.01)
    raise AssertionError("Condition did not complete within test deadline")


def arguments(scene, request_id="observe-1"):
    _, folder, corners, source, _, _ = scene
    return {"setup_root": folder, "tray_id": "Khay A", "source": source,
            "corners": corners, "source_name": "test.png", "request_id": request_id, "diagnostics": "none"}


def test_core_ready_before_evidence_persistence_and_routes_return_202(runtime_scene, monkeypatch):
    from src.system.app import vision_setup_routes as routes
    service, folder, corners, source, _, _ = runtime_scene
    monkeypatch.setattr(routes, "RUNS_DIR", folder.parent)
    monkeypatch.setattr(routes, "get_runtime_service", lambda: service)
    entered, release = threading.Event(), threading.Event()
    reserve = service.budget.reserve

    def blocked_reserve(*args):
        entered.set()
        assert release.wait(5)
        reserve(*args)

    monkeypatch.setattr(service.budget, "reserve", blocked_reserve)
    app = FastAPI()
    app.include_router(routes.router)
    client = TestClient(app)
    data = {"run_id": folder.name, "tray_id": "Khay A", "corners_json": json.dumps(corners.tolist()),
            "request_id": "observe-api", "diagnostics": "none"}
    try:
        response = client.post("/api/vision-setup/inspect/start", data=data,
                               files={"inspection_image": ("test.png", source, "image/png")})
        assert response.status_code == 202
        assert entered.wait(5)
        state = client.get(response.json()["status_url"]).json()
        assert state["core"]["status"] == "READY"
        assert state["auxiliary"]["status"] == "PERSISTING"
        assert state["auxiliary"]["evidence_saved"] is False
        assert not (folder / "inspections").exists()
        compact = client.get(response.json()["status_url"] + "?include_core=false").json()
        assert "result" not in compact["core"]
        core_snapshot = state["core"]["result"]
    finally:
        release.set()
    service.observations.close()
    final = client.get(response.json()["status_url"]).json()
    assert final["core"]["result"] == core_snapshot
    assert final["auxiliary"]["evidence_saved"]
    original_id = final["core"]["result"]["inspection_id"]
    replay = client.get(response.json()["status_url"]).json()
    assert replay["core"]["result"]["inspection_id"] == original_id
    service.observations.records.clear()
    assert client.get(response.json()["status_url"]).json()["core"]["result"]["inspection_id"] == original_id


def test_failed_persistence_does_not_hide_or_authorize_core(runtime_scene, monkeypatch):
    service = runtime_scene[0]

    def failure(*_):
        raise ValueError("simulated disk budget failure")

    monkeypatch.setattr(service.budget, "reserve", failure)
    service.start_inspection(**arguments(runtime_scene))
    service.observations.close()
    state = service.observations.status("observe-1")
    assert state["core"]["status"] == "READY"
    assert state["auxiliary"]["status"] == "FAILED"
    assert not state["auxiliary"]["evidence_saved"]
    assert not state["core"]["result"]["report"]["operational_decision"]["authorized"]
    assert service.journal.status("observe-1")["state"] == "FAILED"


def test_observed_retry_is_not_reexecuted_and_changed_input_is_rejected(runtime_scene, monkeypatch):
    service = runtime_scene[0]
    entered, release = threading.Event(), threading.Event()
    reserve = service.budget.reserve

    def blocked(*args):
        entered.set()
        assert release.wait(5)
        reserve(*args)

    monkeypatch.setattr(service.budget, "reserve", blocked)
    try:
        args = arguments(runtime_scene)
        service.start_inspection(**args)
        assert entered.wait(5)
        assert service.start_inspection(**args)["observation_replay"]
        with pytest.raises(XungĐộtYêuCầu):
            service.start_inspection(**{**args, "corners": args["corners"] + 1})
        service.start_inspection(**{**args, "request_id": "observe-2"})
        with pytest.raises(HàngĐợiĐầy):
            service.start_inspection(**{**args, "request_id": "observe-3"})
        assert service.observations.status("observe-3") is None
    finally:
        release.set()
    wait_for(lambda: service.observations.status("observe-2")["auxiliary"]["status"] == "COMPLETED")
    service.observations.close()
    assert len(list((runtime_scene[1] / "inspections").iterdir())) == 2


def test_core_preview_is_published_before_expensive_charts(runtime_scene, monkeypatch):
    from src.system.thị_giác_vận_hành import xuất_ảnh as renderer
    service, folder, corners, source, _, _ = runtime_scene
    entered, release = threading.Event(), threading.Event()
    original = renderer.tạo_bảng_độ_phủ

    def blocked(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return original(*args, **kwargs)

    monkeypatch.setattr(renderer, "tạo_bảng_độ_phủ", blocked)
    try:
        payload = service.inspect(folder, "Khay A", source, corners, "source.png")
        assert entered.wait(5)
        output = folder / "inspections" / payload["inspection_id"]
        preview = json.loads((output / "core_preview.json").read_text(encoding="utf-8"))
        assert preview["status"] == "READY" and len(preview["images"]) == 3
        assert cv2.imread(str(output / "core_dense_change.png"), cv2.IMREAD_GRAYSCALE) is not None
        assert json.loads((output / "diagnostics.json").read_text())["status"] == "PENDING"
    finally:
        release.set()
    service.diagnostics.close()
    assert json.loads((output / "diagnostics.json").read_text())["status"] == "COMPLETED"


def test_inspection_import_does_not_load_legacy_or_torch():
    code = "import sys; import src.ai_vision.inspection.ai_phan_loai_onnx; assert 'torch' not in sys.modules; assert 'src.ai_vision.inspection.poka_yoke_auditor' not in sys.modules"
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr


def test_observation_page_has_unique_ids_and_separate_core_auxiliary():
    class Page(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids, self.tags = [], []

        def handle_starttag(self, tag, attrs):
            self.tags.append(tag)
            self.ids.extend(value for key, value in attrs if key == "id")

    html = Path("src/system/app/static/vision_setup.html").read_text(encoding="utf-8")
    page = Page()
    page.feed(html)
    assert len(page.ids) == len(set(page.ids))
    assert {"inspection-results-section", "inspection-aux-section", "inspection-core-gallery"} <= set(page.ids)
    assert not {"h1", "p", "footer"} & set(page.tags)
    assert "Smart Vision Carousel" not in html


def test_setup_core_ready_before_images_and_profile_are_saved(runtime_scene, monkeypatch):
    from src.system.app import vision_setup_routes as routes
    from src.ai_vision import setup_runner as script
    service, folder, corners, full, setup, base = runtime_scene
    monkeypatch.setattr(routes, "RUNS_DIR", folder.parent)
    monkeypatch.setattr(routes, "get_runtime_service", lambda: service)
    entered, release = threading.Event(), threading.Event()
    write = script._write_image

    def blocked_write(*args):
        if not entered.is_set():
            entered.set()
            assert release.wait(10)
        write(*args)

    monkeypatch.setattr(script, "_write_image", blocked_write)
    app = FastAPI()
    app.include_router(routes.router)
    client = TestClient(app)
    mask = setup.masks_hốc["hoc_1"]
    ys, xs = (mask > 0).nonzero()
    w, h = mask.shape[1] - 1, mask.shape[0] - 1
    polygon = [[int(xs.min()) / w, int(ys.min()) / h], [int(xs.max()) / w, int(ys.min()) / h],
               [int(xs.max()) / w, int(ys.max()) / h], [int(xs.min()) / w, int(ys.max()) / h]]
    data = {"setup_id": "Khay B", "request_id": "setup-observe",
            "empty_corners_json": json.dumps(corners.tolist()), "occupied_corners_json": json.dumps(corners.tolist()),
            "pockets_json": json.dumps([{"id": "hoc_B", "polygon_uv": polygon}])}
    files = {"empty_image": ("empty.png", cv2.imencode(".png", base)[1].tobytes(), "image/png"),
             "occupied_image": ("full.png", full, "image/png")}
    try:
        response = client.post("/api/vision-setup/run/start", data=data, files=files)
        assert response.status_code == 202
        assert entered.wait(10)
        state = client.get(response.json()["status_url"]).json()
        assert state["core"]["status"] == "READY"
        assert state["core"]["result"]["report"]["profile_saved"] is False
        assert state["auxiliary"]["status"] == "PERSISTING"
        run_id = state["core"]["result"]["inspection_id"]
        assert not (folder.parent / run_id / "setup_reference").exists()
        replay = client.post("/api/vision-setup/run/start", data=data, files=files)
        assert replay.status_code == 202 and replay.json()["observation_replay"]
        assert client.post("/api/vision-setup/run/start", data={**data, "setup_id": "Other"}, files=files).status_code == 409
    finally:
        release.set()
    wait_for(lambda: service.setup_observations.status("setup-observe")["auxiliary"]["status"] == "COMPLETED")
    result = client.get(response.json()["status_url"]).json()
    assert result["core"]["result"] == state["core"]["result"]
    assert result["auxiliary"]["setup_accepted"]
    assert (folder.parent / run_id / "setup_reference" / "setup.json").exists()
    assert (folder.parent / run_id / "registration_reference.jpg").read_bytes() == full


def test_source_audit_and_actual_api_routes_have_no_collisions():
    from scripts.kiem_toan_src import audit
    from src.system.app.main import app
    report = audit(Path.cwd())
    assert not report["syntax_errors"] and not report["route_collisions"]
    assert not report["unused_import_candidates"]
    seen = set()
    for route in app.routes:
        if not hasattr(route, "methods"):
            continue
        for method in route.methods:
            key = (method, route.path)
            assert key not in seen, key
            seen.add(key)
