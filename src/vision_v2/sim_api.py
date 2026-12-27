"""FastAPI router for the headless Raspberry Pi 4 simulation suite."""

import os
from pathlib import Path
import threading

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .simulator import HeadlessPiSimulatorV2, get_host_telemetry

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
router = APIRouter(prefix="/api/v2/sim", tags=["v2-rpi4-simulator"])
_SIM_LOCK = threading.Lock()
_SIM_CACHE: dict[str, HeadlessPiSimulatorV2] = {}


def resolve_sim_ledger_path() -> Path:
    raw = os.environ.get("VISION_V2_SIM_DB", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return (REPOSITORY_ROOT / "runtime_data" / "v2_sim_ledger.sqlite3").resolve()


def get_simulator() -> HeadlessPiSimulatorV2:
    path = resolve_sim_ledger_path()
    key = str(path)
    with _SIM_LOCK:
        if key not in _SIM_CACHE:
            _SIM_CACHE[key] = HeadlessPiSimulatorV2(path)
        return _SIM_CACHE[key]


class RunScenarioPayload(BaseModel):
    thru_beam_clear: bool = True
    force_uncalibrated: bool = False
    include_images: bool = True


class RunAllPayload(BaseModel):
    include_images: bool = False


@router.get("/status")
def sim_status():
    sim = get_simulator()
    scenarios = sim.list_scenarios()
    return {
        "host": get_host_telemetry(),
        "plc": sim.get_plc_state(),
        "real_test1_available": any(s["data_source"] == "REAL_TEST1" and s["available"] for s in scenarios),
        "scenarios": scenarios,
    }


@router.post("/run/{scenario_id}")
def sim_run_scenario(scenario_id: str, payload: RunScenarioPayload | None = None):
    cfg = payload or RunScenarioPayload()
    try:
        return get_simulator().run_scenario(
            scenario_id,
            thru_beam_clear=cfg.thru_beam_clear,
            force_uncalibrated=cfg.force_uncalibrated,
            include_images=cfg.include_images,
        )
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/run-all")
def sim_run_all(payload: RunAllPayload | None = None):
    cfg = payload or RunAllPayload()
    return get_simulator().run_all_scenarios(include_images=cfg.include_images)


@router.post("/reset")
def sim_reset():
    return get_simulator().reset()
