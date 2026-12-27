"""Tests for the headless Raspberry Pi 4 simulation suite and standalone V2 FastAPI app."""

from fastapi.testclient import TestClient
import pytest

from src.layer4_interface.app import create_v2_app
from src.layer4_interface.simulator import HeadlessPiSimulatorV2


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
