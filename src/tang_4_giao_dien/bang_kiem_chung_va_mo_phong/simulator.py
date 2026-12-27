"""Headless Raspberry Pi 4 simulation engine using existing real data + AprilTag scenarios."""

import base64
from dataclasses import asdict
import os
from pathlib import Path
import platform
import shutil
import subprocess
import uuid

import cv2
import numpy as np
import psutil

from src.tang_3_du_lieu_bao_mat.ledger import CustodyLedgerV2
from src.tang_1_phan_cung.plc.plc_bridge import (
    COIL_CAROUSEL_ROTATION,
    COIL_DOOR_CLOSE_ALLOWED,
    COIL_INSPECTION_DONE,
    DISCRETE_THRU_BEAM_CLEAR,
    REG_COMMAND_NONCE,
    REG_ERROR_CODE,
    REG_HEARTBEAT,
    InMemoryPlcTransport,
    PlcInterlockBridge,
)
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.pocket_evaluator import build_tray_profile_v2
from src.tang_2_logic_va_thi_giac.service import QuantityControlServiceV2
from src.dung_chung.types import (
    FiducialSpec,
    PocketSpec,
    PocketState,
    StorageMode,
    TransactionRequestV2,
    TrayProfileV2,
)

REPO_ROOT = Path(__file__).resolve().parents[3]

_STATE_COLORS = {
    PocketState.OCCUPIED: (67, 190, 90),
    PocketState.VACANT: (170, 175, 185),
    PocketState.REVIEW_REQUIRED: (34, 175, 230),
    PocketState.MISALIGNED_HAZARD: (60, 60, 245),
    PocketState.WRONG_TOOL_OR_SIZE: (60, 110, 245),
}

_SCENARIO_META = [
    ("borrow_clean", "Mượn 1 dụng cụ hợp lệ (AprilTag)", "SYNTH_APRILTAG", "PASS"),
    ("multi_borrow_return", "Mượn 2 (P1, P2) + Trả 1 (P3) cùng lúc", "SYNTH_APRILTAG", "PASS"),
    ("cast_shadow_empty", "Bóng đổ 40% lên hốc trống (lọc bóng)", "SYNTH_APRILTAG", "PASS"),
    ("cardboard_spoof_return", "Trả miếng bìa carton giả cùng kích thước", "SYNTH_APRILTAG", "MATERIAL_SPOOF_SUSPECTED"),
    ("stealth_swap_static", "Khai mượn P1 nhưng tráo lén P3 (1-đổi-1)", "SYNTH_APRILTAG", "UNDECLARED_SWAP_DETECTED"),
    ("pre_open_tampering", "Mất P3 trước khi mở cửa (sai lệch sổ cái)", "SYNTH_APRILTAG", "PRE_OPEN_DISCREPANCY"),
    ("tilted_hazard_spillover", "Đặt lệch/tràn bờ P3 (khóa quay trục)", "SYNTH_APRILTAG", "MECHANICAL_HAZARD"),
    ("fod_loose_bolt", "Dị vật bulông rơi ngoài hốc (khóa quay trục)", "SYNTH_APRILTAG", "FOD_DETECTED"),
    ("thru_beam_z_blocked", "2D PASS nhưng cản quang trục Z (PLC khóa)", "SYNTH_APRILTAG", "PASS"),
    ("real_test1_hoc1_vs_empty", "Ảnh thật test1: trống → hoc_1_co_vat", "REAL_TEST1", "REVIEW_REQUIRED"),
    ("real_test1_tra_hoc", "Ảnh thật test1: trống → test_tra_hoc", "REAL_TEST1", "FOD_DETECTED"),
]


def resolve_real_test1_dir(repo_root: Path = REPO_ROOT) -> tuple[Path, dict[str, str]] | None:
    bundled = repo_root / "sim_samples" / "test1_real"
    if (bundled / "empty_rectified.png").is_file():
        return bundled, {
            "empty": "empty_rectified.png",
            "setup_occ": "setup_occupied_rectified.png",
            "hoc1": "hoc_1_co_vat_rectified.png",
            "tra_hoc": "test_tra_hoc_rectified.png",
            "mask1": "hoc_001_mask.png",
            "mask2": "hoc_002_mask.png",
            "mask3": "hoc_003_mask.png",
        }
    dev = repo_root / "scratch_crops" / "vision_debug" / "test1_setup"
    if (dev / "empty_rectified.png").is_file():
        return dev, {
            "empty": "empty_rectified.png",
            "setup_occ": "set_up_hoc_co_vat_rectified.png",
            "hoc1": "hoc_1_co_vat_rectified.png",
            "tra_hoc": "test_tra_hoc__rectified.png",
            "mask1": "hốc_001_mask.png",
            "mask2": "hốc_002_mask.png",
            "mask3": "hốc_003_mask.png",
        }
    return None


def get_host_telemetry() -> dict:
    proc = psutil.Process(os.getpid())
    info = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python_version": platform.python_version(),
        "opencv_version": cv2.__version__,
        "cpu_count": os.cpu_count(),
        "rss_mb": round(proc.memory_info().rss / (1024 * 1024), 1),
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
    return info


def _draw_tool(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, color=(195, 200, 205)) -> None:
    cv2.rectangle(img, (x0, y0), (x1, y1), color, -1)
    cv2.rectangle(img, (x0 + 4, y0 + 18), (x1 - 4, y1 - 18), (115, 125, 140), 2)


def _encode_preview_data_url(
    bgr: np.ndarray,
    profile: TrayProfileV2,
    pockets_meas: dict | None = None,
    max_width: int = 560,
) -> str:
    canvas = bgr.copy()
    for pid, spec in profile.pockets.items():
        pts = np.asarray(spec.polygon_px, dtype=np.int32).reshape((-1, 1, 2))
        meas = pockets_meas.get(pid) if pockets_meas else None
        color = _STATE_COLORS.get(meas.state, (190, 190, 190)) if meas else (210, 190, 80)
        cv2.polylines(canvas, [pts], True, color, 2, cv2.LINE_AA)
        x, y, _, _ = cv2.boundingRect(pts)
        label = f"{pid}:{meas.state.value}" if meas else pid
        cv2.putText(canvas, label, (x, max(16, y - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)
    h, w = canvas.shape[:2]
    if w > max_width:
        scale = max_width / float(w)
        canvas = cv2.resize(canvas, (max_width, max(1, round(h * scale))), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", canvas, [cv2.IMWRITE_JPEG_QUALITY, 80])
    if not ok:
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def _warp_to_camera(canonical_bgr: np.ndarray, cam_wh: tuple[int, int] = (1280, 720)) -> np.ndarray:
    h, w = canonical_bgr.shape[:2]
    cw, ch = cam_wh
    src = np.asarray([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float32)
    dst = np.asarray([[90, 75], [cw - 105, 88], [cw - 75, ch - 68], [72, ch - 82]], dtype=np.float32)
    m = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(canonical_bgr, m, (cw, ch), borderValue=(20, 20, 20))


class HeadlessPiSimulatorV2:
    """Runs deterministic AprilTag & real test1 scenarios through V2 + SQLite + virtual PLC."""

    def __init__(self, ledger_path: Path | str, repo_root: Path = REPO_ROOT):
        self.repo_root = Path(repo_root)
        self.ledger = CustodyLedgerV2(ledger_path)
        self.service = QuantityControlServiceV2(self.ledger)
        self.plc_transport = InMemoryPlcTransport(thru_beam_clear=True)
        self.plc = PlcInterlockBridge(self.plc_transport, watchdog_seconds=2.0)
        self._synth_bundle = self._build_synthetic_bundle()
        self._real_bundle = self._build_real_test1_bundle()
        self.service.register_profile(self._synth_bundle["profile"], {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "IN_SLOT"})
        if self._real_bundle is not None:
            real_p = self._real_bundle["profile"]
            self.service.register_profile(real_p, {pid: "BORROWED" for pid in real_p.pockets})

    def _build_synthetic_bundle(self) -> dict:
        from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.geometry import render_fiducial_tray_canvas

        w, h = 800, 400
        spec = FiducialSpec("SIM_APRILTAG_3P", (10, 11, 12, 13), 400.0, 200.0, tag_margin_mm=20.0)
        empty = render_fiducial_tray_canvas(spec, (w, h), bg_bgr=(38, 40, 44), tag_size_px=56, quiet_zone_px=12)
        pockets = [
            PocketSpec("P1", ((140, 80), (240, 80), (240, 320), (140, 320)), tool_sku="WRENCH_10"),
            PocketSpec("P2", ((248, 80), (348, 80), (348, 320), (248, 320)), tool_sku="WRENCH_12"),
            PocketSpec("P3", ((410, 80), (510, 80), (510, 320), (410, 320)), tool_sku="WRENCH_14"),
        ]
        for p in pockets:
            cv2.fillPoly(empty, [np.asarray(p.polygon_px, dtype=np.int32)], (120, 95, 40))

        full = empty.copy()
        _draw_tool(full, 154, 96, 226, 304, color=(195, 200, 205))
        _draw_tool(full, 262, 96, 334, 304, color=(188, 198, 210))
        _draw_tool(full, 424, 96, 496, 304, color=(205, 198, 190))

        rng = np.random.default_rng(42)
        empty_frames = [
            np.clip(empty.astype(np.int16) + rng.integers(-2, 3, size=empty.shape, dtype=np.int16), 0, 255).astype(np.uint8)
            for _ in range(10)
        ]
        occ_frames = [
            np.clip(full.astype(np.int16) + rng.integers(-2, 3, size=full.shape, dtype=np.int16), 0, 255).astype(np.uint8)
            for _ in range(5)
        ]
        profile = build_tray_profile_v2(
            tray_id="SIM_APRILTAG_3P",
            empty_frames_rect=empty_frames,
            occupied_frames_rect=occ_frames,
            pockets=pockets,
            px_per_mm=2.0,
            storage_mode=StorageMode.SLOT_TRAY,
            fiducial_spec=spec,
        )
        return {"profile": profile, "empty": empty, "full": full}

    def _build_real_test1_bundle(self) -> dict | None:
        resolved = resolve_real_test1_dir(self.repo_root)
        if resolved is None:
            return None
        folder, names = resolved
        empty = cv2.imread(str(folder / names["empty"]))
        setup_occ = cv2.imread(str(folder / names["setup_occ"]))
        hoc1 = cv2.imread(str(folder / names["hoc1"]))
        tra_hoc = cv2.imread(str(folder / names["tra_hoc"]))
        if any(img is None for img in (empty, setup_occ, hoc1, tra_hoc)):
            return None
        pockets = []
        for idx, key in ((1, "mask1"), (2, "mask2"), (3, "mask3")):
            mask = cv2.imread(str(folder / names[key]), cv2.IMREAD_GRAYSCALE)
            if mask is None:
                return None
            cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            poly = cv2.approxPolyDP(max(cnts, key=cv2.contourArea), 2.0, True).reshape(-1, 2)
            pockets.append(PocketSpec(f"hoc_{idx:03d}", tuple((int(x), int(y)) for x, y in poly)))
        profile = build_tray_profile_v2("REAL_TEST1", [empty], [setup_occ], pockets, px_per_mm=2.0)
        return {"profile": profile, "empty": empty, "hoc1": hoc1, "tra_hoc": tra_hoc}

    def list_scenarios(self) -> list[dict]:
        items = []
        for sid, title, source, expected in _SCENARIO_META:
            items.append({
                "scenario_id": sid,
                "title": title,
                "data_source": source,
                "expected_status": expected,
                "available": (source != "REAL_TEST1") or (self._real_bundle is not None),
            })
        return items

    def get_plc_state(self) -> dict:
        return {
            "nonce": self.plc_transport.read_register(REG_COMMAND_NONCE),
            "error_code": self.plc_transport.read_register(REG_ERROR_CODE),
            "heartbeat": self.plc_transport.read_register(REG_HEARTBEAT),
            "inspection_done": self.plc_transport.read_coil(COIL_INSPECTION_DONE),
            "door_close_allowed": self.plc_transport.read_coil(COIL_DOOR_CLOSE_ALLOWED),
            "carousel_rotation_allowed": self.plc_transport.read_coil(COIL_CAROUSEL_ROTATION),
            "thru_beam_clear": self.plc_transport.read_discrete_input(DISCRETE_THRU_BEAM_CLEAR),
        }

    def reset(self) -> dict:
        self.plc_transport = InMemoryPlcTransport(thru_beam_clear=True)
        self.plc = PlcInterlockBridge(self.plc_transport, watchdog_seconds=2.0)
        self.ledger.initialize_tray("SIM_APRILTAG_3P", {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "IN_SLOT"}, overwrite=True)
        if self._real_bundle is not None:
            p = self._real_bundle["profile"]
            self.ledger.initialize_tray("REAL_TEST1", {pid: "BORROWED" for pid in p.pockets}, overwrite=True)
        return {"reset": True, "plc": self.get_plc_state()}

    @staticmethod
    def _synth_frame(empty: np.ndarray, present: set[str]) -> np.ndarray:
        frame = empty.copy()
        coords = {
            "P1": (154, 96, 226, 304, (195, 200, 205)),
            "P2": (262, 96, 334, 304, (188, 198, 210)),
            "P3": (424, 96, 496, 304, (205, 198, 190)),
        }
        for pid in present:
            x0, y0, x1, y1, color = coords[pid]
            _draw_tool(frame, x0, y0, x1, y1, color=color)
        return frame

    def _prepare_scenario(self, scenario_id: str):
        empty = self._synth_bundle["empty"]
        full = self._synth_bundle["full"]
        if scenario_id == "borrow_clean":
            after = self._synth_frame(empty, {"P1", "P3"})
            return "SIM_APRILTAG_3P", {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "IN_SLOT"}, full, after, ("P2",), (), True, True
        if scenario_id == "multi_borrow_return":
            before = self._synth_frame(empty, {"P1", "P2"})
            after = self._synth_frame(empty, {"P3"})
            return "SIM_APRILTAG_3P", {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "BORROWED"}, before, after, ("P1", "P2"), ("P3",), True, True
        if scenario_id == "cast_shadow_empty":
            before = self._synth_frame(empty, {"P2", "P3"})
            shadow_mask = np.zeros(empty.shape[:2], dtype=np.float32)
            cv2.rectangle(shadow_mask, (144, 150), (236, 315), 1.0, -1)
            soft = cv2.GaussianBlur(shadow_mask, (21, 21), 7.0)
            after = np.clip(before.astype(np.float32) * (1.0 - 0.40 * soft[:, :, None]), 0, 255).astype(np.uint8)
            return "SIM_APRILTAG_3P", {"P1": "BORROWED", "P2": "IN_SLOT", "P3": "IN_SLOT"}, before, after, (), (), True, True
        if scenario_id == "cardboard_spoof_return":
            before = self._synth_frame(empty, {"P1", "P2"})
            after = before.copy()
            _draw_tool(after, 424, 96, 496, 304, color=(65, 108, 155))
            return "SIM_APRILTAG_3P", {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "BORROWED"}, before, after, (), ("P3",), True, True
        if scenario_id == "stealth_swap_static":
            after = self._synth_frame(empty, {"P2"})
            cv2.rectangle(after, (424, 96), (496, 304), (40, 120, 220), -1)
            for sy in range(112, 294, 22):
                cv2.line(after, (428, sy), (492, sy + 8), (245, 240, 30), 4)
            return "SIM_APRILTAG_3P", {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "IN_SLOT"}, full, after, ("P1",), (), True, True
        if scenario_id == "pre_open_tampering":
            before = self._synth_frame(empty, {"P1", "P2"})
            after = self._synth_frame(empty, {"P2"})
            return "SIM_APRILTAG_3P", {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "IN_SLOT"}, before, after, ("P1",), (), True, True
        if scenario_id == "tilted_hazard_spillover":
            after = self._synth_frame(empty, {"P1", "P2"})
            pts = np.asarray([[398, 96], [456, 86], [532, 296], [472, 310]], dtype=np.int32)
            cv2.fillPoly(after, [pts], (210, 200, 195))
            return "SIM_APRILTAG_3P", {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "IN_SLOT"}, full, after, (), (), True, True
        if scenario_id == "fod_loose_bolt":
            after = full.copy()
            cv2.rectangle(after, (600, 180), (632, 212), (220, 220, 225), -1)
            return "SIM_APRILTAG_3P", {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "IN_SLOT"}, full, after, (), (), True, True
        if scenario_id == "thru_beam_z_blocked":
            after = self._synth_frame(empty, {"P1", "P3"})
            return "SIM_APRILTAG_3P", {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "IN_SLOT"}, full, after, ("P2",), (), True, False
        if scenario_id == "real_test1_hoc1_vs_empty":
            if self._real_bundle is None:
                raise ValueError("REAL_TEST1 sample images are not available.")
            r = self._real_bundle
            return "REAL_TEST1", {"hoc_001": "BORROWED", "hoc_002": "BORROWED", "hoc_003": "BORROWED"}, r["empty"], r["hoc1"], (), ("hoc_001",), False, True
        if scenario_id == "real_test1_tra_hoc":
            if self._real_bundle is None:
                raise ValueError("REAL_TEST1 sample images are not available.")
            r = self._real_bundle
            return "REAL_TEST1", {"hoc_001": "BORROWED", "hoc_002": "BORROWED", "hoc_003": "BORROWED"}, r["empty"], r["tra_hoc"], (), (), False, True
        raise KeyError(f"Unknown scenario_id '{scenario_id}'.")

    def run_scenario(
        self,
        scenario_id: str,
        *,
        thru_beam_clear: bool = True,
        force_uncalibrated: bool = False,
        include_images: bool = True,
    ) -> dict:
        meta = {sid: (title, src, exp) for sid, title, src, exp in _SCENARIO_META}
        if scenario_id not in meta:
            raise KeyError(f"Unknown scenario_id '{scenario_id}'.")
        title, source, expected = meta[scenario_id]
        tray_id, init_states, before_c, after_c, borrow_ids, return_ids, use_warp, scenario_beam = self._prepare_scenario(scenario_id)
        profile = self.service.profiles[tray_id]
        self.ledger.initialize_tray(tray_id, init_states, overwrite=True)

        if use_warp:
            raw_before = _warp_to_camera(before_c)
            raw_after = _warp_to_camera(after_c)
            b_corners = a_corners = None
        else:
            raw_before, raw_after = before_c, after_c
            pw, ph = profile.rectified_size_wh
            b_corners = a_corners = np.asarray([[0, 0], [pw - 1, 0], [pw - 1, ph - 1], [0, ph - 1]], dtype=np.float32)

        tx_id = f"SIM_{scenario_id}_{uuid.uuid4().hex[:8]}"
        req = TransactionRequestV2(tx_id, tray_id, "SIM_OP_01", borrow_pockets=borrow_ids, return_pockets=return_ids)
        decision, telemetry = self.service.process_slot_transaction(req, raw_before, raw_after, b_corners, a_corners)

        effective_beam = bool(thru_beam_clear and scenario_beam)
        cal_status = "EXPERIMENTAL_LOW_SAMPLE" if force_uncalibrated else profile.calibration_status
        self.plc.send_heartbeat()
        plc_report = self.plc.publish_decision(decision, calibration_status=cal_status, thru_beam_clear=effective_beam)

        dec_dict = asdict(decision)
        dec_dict["status"] = decision.status.value
        from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.pocket_evaluator import inspect_tray_v2
        after_insp = inspect_tray_v2(profile, after_c, telemetry["localization_method"])
        pocket_details = {
            pid: {"state": m.state.value, "core_coverage": round(m.core_coverage, 4), "ring_coverage": round(m.ring_coverage, 4), "reasons": list(m.reasons)}
            for pid, m in after_insp.pockets.items()
        }
        before_prev = _encode_preview_data_url(before_c, profile) if include_images else None
        after_prev = _encode_preview_data_url(after_c, profile, after_insp.pockets) if include_images else None
        matched = (dec_dict["status"] == expected)
        if scenario_id == "thru_beam_z_blocked":
            matched = matched and (not plc_report.authorized_rotation) and (plc_report.error_code == 104)
        return {
            "scenario_id": scenario_id,
            "title": title,
            "data_source": source,
            "expected_status": expected,
            "matched_expectation": matched,
            "decision": dec_dict,
            "plc_report": asdict(plc_report),
            "telemetry": telemetry,
            "pocket_details": pocket_details,
            "before_preview": before_prev,
            "after_preview": after_prev,
            "host_telemetry": get_host_telemetry(),
        }

    def run_all_scenarios(self, include_images: bool = False) -> dict:
        results = []
        for item in self.list_scenarios():
            if not item["available"]:
                continue
            res = self.run_scenario(item["scenario_id"], include_images=include_images)
            results.append(res)
        totals = [r["telemetry"]["total_ms"] for r in results]
        return {
            "total": len(results),
            "passed_expectations": sum(1 for r in results if r["matched_expectation"]),
            "p50_total_ms": round(float(np.percentile(totals, 50)), 2) if totals else 0.0,
            "p95_total_ms": round(float(np.percentile(totals, 95)), 2) if totals else 0.0,
            "host_telemetry": get_host_telemetry(),
            "results": results,
        }
