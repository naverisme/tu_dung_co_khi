"""Reproducible latency and correctness benchmark for the V2 quantity control core."""

import json
from pathlib import Path
import sys
import tempfile
from time import perf_counter

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.tang_2_logic_va_thi_giac.service import QuantityControlServiceV2
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.change_detector import compare_before_after_pockets
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.geometry import render_fiducial_tray_canvas
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.pocket_evaluator import build_tray_profile_v2, inspect_tray_v2
from src.tang_3_du_lieu_bao_mat.ledger import CustodyLedgerV2
from src.dung_chung.types import FiducialSpec, PocketSpec, TransactionRequestV2


def _draw_tool(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, color=(195, 200, 205)) -> None:
    cv2.rectangle(img, (x0, y0), (x1, y1), color, -1)
    cv2.rectangle(img, (x0 + 6, y0 + 24), (x1 - 6, y1 - 24), (110, 120, 135), 2)


def benchmark_synthetic_1080p_apriltag() -> dict:
    w, h = 1600, 800
    spec = FiducialSpec("BENCH_1080P", (1, 2, 3, 4), 400.0, 200.0, tag_margin_mm=18.0)
    empty = render_fiducial_tray_canvas(spec, (w, h), bg_bgr=(38, 40, 44), tag_size_px=80, quiet_zone_px=16)
    pockets = [
        PocketSpec(f"P{i + 1}", (
            (180 + i * 210, 140), (350 + i * 210, 140),
            (350 + i * 210, 660), (180 + i * 210, 660),
        ))
        for i in range(6)
    ]
    for p in pockets:
        cv2.fillPoly(empty, [np.asarray(p.polygon_px, dtype=np.int32)], (120, 95, 40))

    full = empty.copy()
    for p in pockets:
        (x0, y0), _, (x1, y1), _ = p.polygon_px
        _draw_tool(full, x0 + 20, y0 + 25, x1 - 20, y1 - 25)

    # Borrow P2 and return P2 later; test borrow P2 + stealth swap P5.
    borrowed = full.copy()
    cv2.fillPoly(borrowed, [np.asarray(pockets[1].polygon_px, dtype=np.int32)], (120, 95, 40))

    # Mild perspective warp onto a 1920x1080 camera frame.
    src = np.asarray([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float32)
    dst = np.asarray([[160, 120], [1750, 140], [1780, 960], [130, 940]], dtype=np.float32)
    m = cv2.getPerspectiveTransform(src, dst)
    raw_before = cv2.warpPerspective(full, m, (1920, 1080), borderValue=(20, 20, 20))
    raw_after = cv2.warpPerspective(borrowed, m, (1920, 1080), borderValue=(20, 20, 20))

    t_build = perf_counter()
    profile = build_tray_profile_v2("BENCH_1080P", [empty], [full], pockets, px_per_mm=4.0, fiducial_spec=spec)
    build_ms = (perf_counter() - t_build) * 1000.0

    with tempfile.TemporaryDirectory() as tmp:
        service = QuantityControlServiceV2(CustodyLedgerV2(Path(tmp) / "bench.sqlite3"))
        service.register_profile(profile)
        # Warm-up
        service.process_slot_transaction(
            TransactionRequestV2("WARM", "BENCH_1080P", "OP_1", borrow_pockets=("P2",)),
            raw_before, raw_after,
        )
        timings = []
        service.ledger.initialize_tray("BENCH_1080P", {p.pocket_id: "IN_SLOT" for p in pockets}, overwrite=True)
        for i in range(5):
            dec, tel = service.process_slot_transaction(
                TransactionRequestV2(f"TX_{i}", "BENCH_1080P", "OP_1", borrow_pockets=("P2",)),
                raw_before, raw_after,
            )
            timings.append(tel)
            service.ledger.initialize_tray("BENCH_1080P", {p.pocket_id: "IN_SLOT" for p in pockets}, overwrite=True)
    return {
        "scenario": "synthetic_1920x1080_apriltag_6_pockets",
        "build_profile_ms": round(build_ms, 2),
        "median_total_ms": round(float(np.median([t["total_ms"] for t in timings])), 2),
        "median_rectify_before_ms": round(float(np.median([t["rectify_before_ms"] for t in timings])), 2),
        "median_rectify_after_ms": round(float(np.median([t["rectify_after_ms"] for t in timings])), 2),
        "median_anti_swap_diff_ms": round(float(np.median([t["anti_swap_diff_ms"] for t in timings])), 2),
        "median_inspect_before_ms": round(float(np.median([t["inspect_before_ms"] for t in timings])), 2),
        "median_inspect_after_ms": round(float(np.median([t["inspect_after_ms"] for t in timings])), 2),
        "verdict": dec.status.value,
        "observed_borrowed": list(dec.observed_borrowed),
        "note": "Desktop CPU measurement only; must re-benchmark on target Raspberry Pi 4 ARM64.",
    }


def benchmark_real_test1() -> dict:
    base = Path("scratch_crops/vision_debug/test1_setup")
    if not (base / "empty_rectified.png").is_file():
        return {"scenario": "real_test1", "skipped": True}
    empty = cv2.imread(str(base / "empty_rectified.png"))
    setup_occ = cv2.imread(str(base / "set_up_hoc_co_vat_rectified.png"))
    one_tool = cv2.imread(str(base / "hoc_1_co_vat_rectified.png"))
    pockets = []
    for idx in (1, 2, 3):
        mask = cv2.imread(str(base / f"hốc_{idx:03d}_mask.png"), cv2.IMREAD_GRAYSCALE)
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        poly = cv2.approxPolyDP(max(cnts, key=cv2.contourArea), 2.0, True).reshape(-1, 2)
        pockets.append(PocketSpec(f"hoc_{idx:03d}", tuple((int(x), int(y)) for x, y in poly)))
    profile = build_tray_profile_v2("test1_real", [empty], [setup_occ], pockets, px_per_mm=2.0)
    insp_empty = inspect_tray_v2(profile, empty)
    insp_one = inspect_tray_v2(profile, one_tool)
    diffs = compare_before_after_pockets(profile, empty, one_tool)
    return {
        "scenario": "real_test1_rectified",
        "size_wh": list(profile.rectified_size_wh),
        "inspect_empty_ms": round(insp_empty.elapsed_ms, 2),
        "inspect_one_tool_ms": round(insp_one.elapsed_ms, 2),
        "empty_states": {k: v.state.value for k, v in insp_empty.pockets.items()},
        "one_tool_states": {k: v.state.value for k, v in insp_one.pockets.items()},
        "diff_suspected_swap": {k: v.suspected_swap for k, v in diffs.items()},
    }


def main() -> None:
    print(json.dumps({
        "opencv_version": cv2.__version__,
        "synthetic": benchmark_synthetic_1080p_apriltag(),
        "real_test1": benchmark_real_test1(),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
