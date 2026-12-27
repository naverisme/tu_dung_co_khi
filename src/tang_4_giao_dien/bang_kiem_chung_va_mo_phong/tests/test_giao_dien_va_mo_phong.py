"""Kiem thu API, giao dien web offline, dong goi Pi 4 va bo gia lap khong dau."""

import json
import tarfile

import cv2
from fastapi import FastAPI
from fastapi.testclient import TestClient
import numpy as np
import pytest

from src.dung_chung.types import PocketSpec, PocketState, StorageMode
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.pocket_evaluator import build_tray_profile_v2
from src.tang_4_giao_dien.app import create_v2_app
from src.tang_4_giao_dien.bang_kiem_chung_va_mo_phong.api import router as v2_router
from src.tang_4_giao_dien.bang_kiem_chung_va_mo_phong.simulator import HeadlessPiSimulatorV2


def _rect_poly(x0: int, y0: int, x1: int, y1: int) -> tuple[tuple[int, int], ...]:
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _make_empty_tray(w: int = 800, h: int = 400, foam_bgr=(38, 40, 44)) -> np.ndarray:
    return np.full((h, w, 3), foam_bgr, dtype=np.uint8)


def _draw_tool(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, color=(190, 195, 200)) -> None:
    cv2.rectangle(img, (x0, y0), (x1, y1), color, -1)
    cv2.rectangle(img, (x0 + 4, y0 + 18), (x1 - 4, y1 - 18), (120, 130, 145), 2)


def _build_three_pocket_setup(w: int = 800, h: int = 400):
    pockets = [
        PocketSpec("P1", _rect_poly(100, 80, 190, 320), tool_sku="WRENCH_10"),
        PocketSpec("P2", _rect_poly(196, 80, 286, 320), tool_sku="WRENCH_12"),  # only 6 px gap from P1
        PocketSpec("P3", _rect_poly(360, 80, 450, 320), tool_sku="WRENCH_14"),
    ]
    empty = _make_empty_tray(w, h)
    # Paint recessed pocket floors slightly cyan to mimic foam cutout bottoms.
    for spec in pockets:
        pts = np.asarray(spec.polygon_px, dtype=np.int32)
        cv2.fillPoly(empty, [pts], (120, 95, 40))

    full = empty.copy()
    _draw_tool(full, 112, 95, 178, 305, color=(195, 200, 205))
    _draw_tool(full, 208, 95, 274, 305, color=(185, 195, 210))
    _draw_tool(full, 372, 95, 438, 305, color=(205, 198, 190))

    profile = build_tray_profile_v2(
        tray_id="TRAY_V2_SYNTH",
        empty_frames_rect=[empty],
        occupied_frames_rect=[full],
        pockets=pockets,
        px_per_mm=2.0,
        storage_mode=StorageMode.SLOT_TRAY,
    )
    return profile, empty, full


def _frame_with_states(empty: np.ndarray, occupied_map: dict[str, tuple[int, int, int, int]]) -> np.ndarray:
    frame = empty.copy()
    for x0, y0, x1, y1 in occupied_map.values():
        _draw_tool(frame, x0, y0, x1, y1)
    return frame


def test_v2_api_endpoints_health_ledger_and_bulk(monkeypatch, tmp_path):
    monkeypatch.setenv("VISION_V2_LEDGER_DB", str(tmp_path / "api_v2.sqlite3"))
    app = FastAPI()
    app.include_router(v2_router)
    client = TestClient(app)

    h = client.get("/api/v2/quantity/health")
    assert h.status_code == 200
    assert h.json()["plc_written"] is False

    init = client.post("/api/v2/quantity/ledger/TRAY_API_1/init", json={
        "pocket_states": {"P1": "IN_SLOT", "P2": "BORROWED"},
        "storage_mode": "SLOT_TRAY",
    })
    assert init.status_code == 200
    read = client.get("/api/v2/quantity/ledger/TRAY_API_1")
    assert read.status_code == 200
    assert len(read.json()["pockets"]) == 2
    assert client.get("/api/v2/quantity/ledger/MISSING_TRAY").status_code == 404

    bulk = client.post("/api/v2/quantity/reconcile-bulk", json={
        "transaction_id": "API_BULK_01",
        "tray_id": "BIN_API",
        "operator_id": "OP_01",
        "before_reading": {"weight_grams": 500.0, "tare_grams": 100.0, "unit_weight_grams": 20.0},
        "after_reading": {"weight_grams": 460.0, "tare_grams": 100.0, "unit_weight_grams": 20.0},
        "requested_delta": -2,
    })
    assert bulk.status_code == 200
    assert bulk.json()["status"] == "PASS"
    assert bulk.json()["ledger_committed"] is True


def test_v2_api_full_slot_lifecycle_and_supervisor_resolve(monkeypatch, tmp_path):
    monkeypatch.setenv("VISION_V2_LEDGER_DB", str(tmp_path / "lifecycle.sqlite3"))
    monkeypatch.setenv("VISION_V2_PROFILES_DIR", str(tmp_path / "profiles"))
    app = FastAPI()
    app.include_router(v2_router)
    client = TestClient(app)

    profile, empty, full = _build_three_pocket_setup()
    empty_png = cv2.imencode(".png", empty)[1].tobytes()
    full_png = cv2.imencode(".png", full)[1].tobytes()
    pockets_payload = [
        {"pocket_id": p.pocket_id, "polygon_px": [list(pt) for pt in p.polygon_px], "tool_sku": p.tool_sku}
        for p in profile.pockets.values()
    ]

    setup_res = client.post(
        "/api/v2/quantity/setup-profile",
        data={"tray_id": "TRAY_LIFE_01", "px_per_mm": "2.0", "pockets_json": json.dumps(pockets_payload)},
        files=[
            ("empty_images", ("empty.png", empty_png, "image/png")),
            ("occupied_images", ("full.png", full_png, "image/png")),
        ],
    )
    assert setup_res.status_code == 200
    assert setup_res.json()["has_material_refs"] is True
    assert any(p["tray_id"] == "TRAY_LIFE_01" for p in client.get("/api/v2/quantity/profiles").json()["profiles"])

    borrowed = _frame_with_states(empty, {"P2": (208, 95, 274, 305), "P3": (372, 95, 438, 305)})
    borrowed_png = cv2.imencode(".png", borrowed)[1].tobytes()
    b_res = client.post(
        "/api/v2/quantity/reconcile-slot",
        data={
            "transaction_id": "LIFE_TX_B1", "tray_id": "TRAY_LIFE_01", "operator_id": "OP_12",
            "borrow_pockets_json": json.dumps(["P1"]),
        },
        files={"before_image": ("b.png", full_png, "image/png"), "after_image": ("a.png", borrowed_png, "image/png")},
    )
    assert b_res.status_code == 200
    assert b_res.json()["decision"]["status"] == "PASS"
    assert b_res.json()["decision"]["ledger_committed"] is True

    # Return a cardboard cutout into P1 -> vetoed as MATERIAL_SPOOF_SUSPECTED.
    spoof = borrowed.copy()
    _draw_tool(spoof, 112, 95, 178, 305, color=(65, 108, 155))
    spoof_png = cv2.imencode(".png", spoof)[1].tobytes()
    s_res = client.post(
        "/api/v2/quantity/reconcile-slot",
        data={
            "transaction_id": "LIFE_TX_S1", "tray_id": "TRAY_LIFE_01", "operator_id": "OP_12",
            "return_pockets_json": json.dumps(["P1"]),
        },
        files={"before_image": ("b.png", borrowed_png, "image/png"), "after_image": ("a.png", spoof_png, "image/png")},
    )
    assert s_res.status_code == 200
    assert s_res.json()["decision"]["status"] == "MATERIAL_SPOOF_SUSPECTED"
    assert s_res.json()["decision"]["ledger_committed"] is False

    summary = client.get("/api/v2/quantity/ledger/TRAY_LIFE_01").json()
    assert summary["open_discrepancy_count"] == 1
    disc_id = summary["discrepancies"][0]["discrepancy_id"]

    res_ok = client.post(f"/api/v2/quantity/discrepancies/{disc_id}/resolve", json={
        "supervisor_id": "SUP_01",
        "action": "KEEP_LEDGER_STATE",
        "note": "Removed cardboard cutout; wrench remains borrowed by OP_12.",
    })
    assert res_ok.status_code == 200
    assert client.get("/api/v2/quantity/ledger/TRAY_LIFE_01").json()["open_discrepancy_count"] == 0

    # Duplicate resolution must be rejected.
    res_dup = client.post(f"/api/v2/quantity/discrepancies/{disc_id}/resolve", json={
        "supervisor_id": "SUP_02", "action": "MARK_LOST", "note": "duplicate attempt",
    })
    assert res_dup.status_code == 400


def test_simulator_runs_all_synthetic_scenarios_with_exact_expected_outcomes(tmp_path):
    sim = HeadlessPiSimulatorV2(tmp_path / "sim.sqlite3")
    synth = [s for s in sim.list_scenarios() if s["data_source"] == "SYNTH_APRILTAG"]
    assert len(synth) == 9
    for meta in synth:
        result = sim.run_scenario(meta["scenario_id"], include_images=False)
        assert result["matched_expectation"] is True, (
            f"Scenario {meta['scenario_id']} got {result['decision']['status']} "
            f"(expected {meta['expected_status']}), reasons={result['decision']['reasons']}"
        )
        assert result["telemetry"]["localization_method"] == "FIDUCIAL_TAGS"


def test_simulator_force_uncalibrated_blocks_plc_rotation_even_on_pass(tmp_path):
    sim = HeadlessPiSimulatorV2(tmp_path / "uncal.sqlite3")
    result = sim.run_scenario("borrow_clean", force_uncalibrated=True, include_images=False)
    assert result["decision"]["status"] == "PASS"
    assert result["plc_report"]["authorized_rotation"] is False
    assert "UNVERIFIED_CALIBRATION" in result["plc_report"]["reasons"]


def test_simulator_real_test1_scenarios_work_on_existing_data(tmp_path):
    sim = HeadlessPiSimulatorV2(tmp_path / "real.sqlite3")
    if not any(s["data_source"] == "REAL_TEST1" and s["available"] for s in sim.list_scenarios()):
        pytest.skip("real test1 sample data not present")
    r1 = sim.run_scenario("real_test1_hoc1_vs_empty", include_images=True)
    assert r1["pocket_details"]["hoc_001"]["state"] == "OCCUPIED"
    assert r1["before_preview"].startswith("data:image/jpeg;base64,")
    assert r1["after_preview"].startswith("data:image/jpeg;base64,")
    assert r1["matched_expectation"] is True

    r2 = sim.run_scenario("real_test1_tra_hoc", include_images=False)
    assert r2["matched_expectation"] is True


def test_standalone_v2_app_serves_ui_and_sim_api_end_to_end(monkeypatch, tmp_path):
    monkeypatch.setenv("VISION_V2_SIM_DB", str(tmp_path / "app_sim.sqlite3"))
    monkeypatch.setenv("VISION_V2_LEDGER_DB", str(tmp_path / "app_ledger.sqlite3"))
    client = TestClient(create_v2_app())

    for route in ("/", "/v2-quantity"):
        page = client.get(route)
        assert page.status_code == 200
        assert "http://" not in page.text and "https://" not in page.text

    status = client.get("/api/v2/sim/status")
    assert status.status_code == 200
    assert len(status.json()["scenarios"]) >= 9

    spoof = client.post("/api/v2/sim/run/cardboard_spoof_return", json={"include_images": True})
    assert spoof.status_code == 200
    assert spoof.json()["decision"]["status"] == "MATERIAL_SPOOF_SUSPECTED"
    assert spoof.json()["after_preview"].startswith("data:image/jpeg;base64,")

    suite = client.post("/api/v2/sim/run-all", json={"include_images": False})
    assert suite.status_code == 200
    assert suite.json()["passed_expectations"] == suite.json()["total"]

    rst = client.post("/api/v2/sim/reset")
    assert rst.status_code == 200
    assert rst.json()["reset"] is True


def test_v2_quantity_ui_route_serves_offline_dashboard():
    from src.tang_4_giao_dien.app import app

    res = TestClient(app).get("/v2-quantity")
    assert res.status_code == 200
    html = res.text
    assert "/api/v2/quantity/" in html
    assert "http://" not in html and "https://" not in html


def test_export_rpi4_bundle_is_lean_and_excludes_scratch_and_data(tmp_path):
    exporter = pytest.importorskip("src.tang_4_giao_dien.bang_kiem_chung_va_mo_phong.scripts.export_rpi4_bundle")
    export_bundle = exporter.export_bundle

    lean_out = tmp_path / "rpi4_v2_lean.tar.gz"
    lean_summary = export_bundle(lean_out, include_real_samples=False)
    assert lean_out.is_file()
    assert lean_summary["size_bytes"] < 500 * 1024
    with tarfile.open(lean_out, "r:gz") as tar:
        names = tar.getnames()
    assert "src/tang_4_giao_dien/bang_kiem_chung_va_mo_phong/simulator.py" in names
    assert "src/tang_4_giao_dien/app.py" in names
    assert "src/tang_4_giao_dien/bang_kiem_chung_va_mo_phong/scripts/run_sim_server.py" in names
    assert "start_sim_server_rpi4.sh" in names
    assert "run_on_rpi4.sh" in names
    assert not any(n.startswith(("scratch_crops/", "data/")) for n in names)

    full_out = tmp_path / "rpi4_v2_full.tar.gz"
    full_summary = export_bundle(full_out, include_real_samples=True)
    assert full_summary["size_bytes"] < 6 * 1024 * 1024
    with tarfile.open(full_out, "r:gz") as tar:
        full_names = tar.getnames()
    assert not any(n.startswith(("scratch_crops/", "data/")) for n in full_names)
    if full_summary["real_sample_files"] > 0:
        assert "sim_samples/test1_real/empty_rectified.png" in full_names
