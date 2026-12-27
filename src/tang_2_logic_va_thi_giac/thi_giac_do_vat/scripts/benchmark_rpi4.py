"""Portable Raspberry Pi 4 ARM64 / Desktop benchmark for the V2 core."""

import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
from time import perf_counter

import cv2
import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.tang_2_logic_va_thi_giac.service import QuantityControlServiceV2  # noqa: E402
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.geometry import render_fiducial_tray_canvas  # noqa: E402
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.pocket_evaluator import build_tray_profile_v2, inspect_tray_v2  # noqa: E402
from src.tang_3_du_lieu_bao_mat.ledger import CustodyLedgerV2  # noqa: E402
from src.dung_chung.types import FiducialSpec, PocketSpec, TransactionRequestV2  # noqa: E402


def _draw_tool(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, color=(195, 200, 205)) -> None:
    cv2.rectangle(img, (x0, y0), (x1, y1), color, -1)
    cv2.rectangle(img, (x0 + 4, y0 + 16), (x1 - 4, y1 - 16), (110, 120, 135), 2)


def _system_info() -> dict:
    info = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python_version": platform.python_version(),
        "opencv_version": cv2.__version__,
        "cpu_count": os.cpu_count(),
        "ram_total_mb": round(psutil.virtual_memory().total / (1024 * 1024), 1),
    }
    if platform.system() == "Linux":
        cpuinfo = Path("/proc/cpuinfo")
        if cpuinfo.is_file():
            for line in cpuinfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("Model"):
                    info["pi_model"] = line.split(":", 1)[1].strip()
                    break
        if shutil.which("vcgencmd"):
            for key, cmd in (("temp", ["vcgencmd", "measure_temp"]), ("throttled", ["vcgencmd", "get_throttled"])):
                try:
                    info[f"rpi_{key}"] = subprocess.check_output(cmd, text=True, timeout=3).strip()
                except Exception:
                    pass
        info["video_devices"] = sorted(str(p) for p in Path("/dev").glob("video*"))
    return info


def _sweep_case(rect_wh: tuple[int, int], px_per_mm: float, threads: int, repeats: int = 5) -> dict:
    cv2.setNumThreads(threads)
    w, h = rect_wh
    spec = FiducialSpec(f"RPI_{w}x{h}", (1, 2, 3, 4), 400.0, 200.0, tag_margin_mm=18.0)
    tag_px = max(36, int(round(80 * (w / 1600.0))))
    pad_px = max(8, int(round(16 * (w / 1600.0))))
    empty = render_fiducial_tray_canvas(spec, (w, h), bg_bgr=(38, 40, 44), tag_size_px=tag_px, quiet_zone_px=pad_px)
    scale_x, scale_y = w / 1600.0, h / 800.0
    pockets = [
        PocketSpec(f"P{i + 1}", (
            (int((180 + i * 210) * scale_x), int(140 * scale_y)),
            (int((350 + i * 210) * scale_x), int(140 * scale_y)),
            (int((350 + i * 210) * scale_x), int(660 * scale_y)),
            (int((180 + i * 210) * scale_x), int(660 * scale_y)),
        ))
        for i in range(6)
    ]
    for p in pockets:
        cv2.fillPoly(empty, [np.asarray(p.polygon_px, dtype=np.int32)], (120, 95, 40))

    full = empty.copy()
    for p in pockets:
        (x0, y0), _, (x1, y1), _ = p.polygon_px
        _draw_tool(full, x0 + max(6, int(20 * scale_x)), y0 + max(6, int(25 * scale_y)),
                   x1 - max(6, int(20 * scale_x)), y1 - max(6, int(25 * scale_y)))
    borrowed = full.copy()
    cv2.fillPoly(borrowed, [np.asarray(pockets[1].polygon_px, dtype=np.int32)], (120, 95, 40))

    cam_w, cam_h = (1920, 1080) if w >= 1200 else (1280, 720)
    src = np.asarray([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float32)
    dst = np.asarray([
        [cam_w * 0.08, cam_h * 0.11], [cam_w * 0.91, cam_h * 0.13],
        [cam_w * 0.93, cam_h * 0.89], [cam_w * 0.07, cam_h * 0.87],
    ], dtype=np.float32)
    warp_m = cv2.getPerspectiveTransform(src, dst)
    raw_before = cv2.warpPerspective(full, warp_m, (cam_w, cam_h), borderValue=(20, 20, 20))
    raw_after = cv2.warpPerspective(borrowed, warp_m, (cam_w, cam_h), borderValue=(20, 20, 20))

    t0 = perf_counter()
    profile = build_tray_profile_v2(spec.tray_id, [empty], [full], pockets, px_per_mm=px_per_mm, fiducial_spec=spec)
    build_ms = (perf_counter() - t0) * 1000.0

    proc = psutil.Process(os.getpid())
    with tempfile.TemporaryDirectory() as tmp:
        service = QuantityControlServiceV2(CustodyLedgerV2(Path(tmp) / "bench.sqlite3"))
        service.register_profile(profile)
        # Warm-up
        service.process_slot_transaction(
            TransactionRequestV2("WARM", spec.tray_id, "OP_1", borrow_pockets=("P2",)), raw_before, raw_after,
        )
        timings = []
        for idx in range(repeats):
            service.ledger.initialize_tray(spec.tray_id, {p.pocket_id: "IN_SLOT" for p in pockets}, overwrite=True)
            dec, tel = service.process_slot_transaction(
                TransactionRequestV2(f"TX_{idx}", spec.tray_id, "OP_1", borrow_pockets=("P2",)), raw_before, raw_after,
            )
            timings.append(tel)
        rss_mb = round(proc.memory_info().rss / (1024 * 1024), 1)

    return {
        "rectified_wh": [w, h],
        "camera_wh": [cam_w, cam_h],
        "px_per_mm": px_per_mm,
        "threads": threads,
        "build_profile_ms": round(build_ms, 2),
        "p50_total_ms": round(float(np.percentile([t["total_ms"] for t in timings], 50)), 2),
        "p95_total_ms": round(float(np.percentile([t["total_ms"] for t in timings], 95)), 2),
        "p50_rectify_ms": round(float(np.percentile([t["rectify_after_ms"] for t in timings], 50)), 2),
        "p50_anti_swap_diff_ms": round(float(np.percentile([t["anti_swap_diff_ms"] for t in timings], 50)), 2),
        "p50_inspect_ms": round(float(np.percentile([t["inspect_after_ms"] for t in timings], 50)), 2),
        "p50_material_verify_ms": round(float(np.percentile([t["material_verify_ms"] for t in timings], 50)), 2),
        "rss_mb": rss_mb,
        "verdict": dec.status.value,
    }


def _check_real_test1() -> dict:
    base = ROOT / "scratch_crops" / "vision_debug" / "test1_setup"
    if not (base / "empty_rectified.png").is_file():
        return {"skipped": True}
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
    return {
        "size_wh": list(profile.rectified_size_wh),
        "inspect_empty_ms": round(insp_empty.elapsed_ms, 2),
        "inspect_one_tool_ms": round(insp_one.elapsed_ms, 2),
        "empty_states": {k: v.state.value for k, v in insp_empty.pockets.items()},
        "one_tool_states": {k: v.state.value for k, v in insp_one.pockets.items()},
    }


def main() -> None:
    sweeps = []
    for rect_wh, ppm in (((1600, 800), 4.0), ((800, 400), 2.0)):
        for threads in (1, 2, 4):
            sweeps.append(_sweep_case(rect_wh, ppm, threads))
    print(json.dumps({"system": _system_info(), "sweeps": sweeps, "real_test1": _check_real_test1()}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
