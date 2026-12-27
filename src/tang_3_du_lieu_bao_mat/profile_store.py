"""Persistent, checksum-verified disk store for TrayProfileV2 (arrays.npz + profile.json)."""

from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import re

import numpy as np

from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.pocket_evaluator import DEFAULT_POCKET_POLICY, build_pocket_mask_cache, compute_grad_magnitude, to_lab_f32
from src.dung_chung.types import (
    CameraCalibration,
    FiducialSpec,
    MaterialReference,
    PocketCalibration,
    PocketSpec,
    StorageMode,
    TrayProfileV2,
)

SCHEMA_VERSION = "vision_v2_profile.v1"
_TRAY_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def validate_tray_id(tray_id: str) -> str:
    if not isinstance(tray_id, str) or not _TRAY_ID_RE.fullmatch(tray_id):
        raise ValueError("tray_id must match ^[A-Za-z0-9_-]{1,64}$ (no path separators or spaces).")
    return tray_id


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_tray_profile_v2(profile: TrayProfileV2, profile_dir: Path | str) -> Path:
    """Persist TrayProfileV2 atomically with SHA-256 checksum over lossless arrays.npz."""
    validate_tray_id(profile.tray_id)
    target = Path(profile_dir)
    target.mkdir(parents=True, exist_ok=True)
    arrays = {
        "baseline_bgr": profile.baseline_bgr,
        "noise_threshold_lab": profile.noise_threshold_lab,
        "stable_bg_mask": profile.stable_bg_mask,
    }
    if profile.camera_calibration is not None:
        arrays["camera_matrix"] = np.asarray(profile.camera_calibration.camera_matrix, dtype=np.float64)
        arrays["dist_coeffs"] = np.asarray(profile.camera_calibration.dist_coeffs, dtype=np.float64)
    npz_tmp = target / ".arrays.npz.tmp"
    npz_path = target / "arrays.npz"
    with open(npz_tmp, "wb") as handle:
        np.savez_compressed(handle, **arrays)
    os.replace(npz_tmp, npz_path)

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "arrays_sha256": _sha256_file(npz_path),
        "tray_id": profile.tray_id,
        "storage_mode": profile.storage_mode.value,
        "rectified_size_wh": list(profile.rectified_size_wh),
        "px_per_mm": float(profile.px_per_mm),
        "calibration_status": profile.calibration_status,
        "fiducial_spec": asdict(profile.fiducial_spec) if profile.fiducial_spec is not None else None,
        "camera_calibration_size_wh": (
            list(profile.camera_calibration.image_size_wh) if profile.camera_calibration is not None else None
        ),
        "pockets": {pid: asdict(spec) for pid, spec in profile.pockets.items()},
        "calibrations": {pid: asdict(cal) for pid, cal in profile.calibrations.items()},
        "material_references": {pid: asdict(ref) for pid, ref in profile.material_references.items()},
    }
    json_tmp = target / ".profile.json.tmp"
    json_path = target / "profile.json"
    json_tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(json_tmp, json_path)
    return target


def load_tray_profile_v2(profile_dir: Path | str, policy: dict | None = None) -> TrayProfileV2:
    """Load and checksum-verify TrayProfileV2, rebuilding runtime LAB/grad/ROI caches."""
    target = Path(profile_dir)
    json_path = target / "profile.json"
    npz_path = target / "arrays.npz"
    if not json_path.is_file() or not npz_path.is_file():
        raise FileNotFoundError(f"Profile files missing in {target}.")
    manifest = json.loads(json_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"Unsupported profile schema_version: {manifest.get('schema_version')}.")
    actual_sha = _sha256_file(npz_path)
    if actual_sha != manifest.get("arrays_sha256"):
        raise ValueError(f"Profile arrays checksum mismatch for '{manifest.get('tray_id')}'.")

    cfg = {**DEFAULT_POCKET_POLICY, **(policy or {})}
    with np.load(npz_path, allow_pickle=False) as data:
        baseline_bgr = np.asarray(data["baseline_bgr"], dtype=np.uint8).copy()
        noise_threshold = np.asarray(data["noise_threshold_lab"], dtype=np.float32).copy()
        stable_bg_mask = np.asarray(data["stable_bg_mask"], dtype=np.uint8).copy()
        cam_cal = None
        if manifest.get("camera_calibration_size_wh") and "camera_matrix" in data.files:
            cw, ch = manifest["camera_calibration_size_wh"]
            cam_cal = CameraCalibration(
                camera_matrix=np.asarray(data["camera_matrix"], dtype=np.float64).copy(),
                dist_coeffs=np.asarray(data["dist_coeffs"], dtype=np.float64).copy(),
                image_size_wh=(int(cw), int(ch)),
            )

    w, h = int(manifest["rectified_size_wh"][0]), int(manifest["rectified_size_wh"][1])
    px_per_mm = float(manifest["px_per_mm"])
    fid_raw = manifest.get("fiducial_spec")
    fid_spec = (
        FiducialSpec(
            tray_id=fid_raw["tray_id"],
            tag_ids_tl_tr_br_bl=tuple(int(v) for v in fid_raw["tag_ids_tl_tr_br_bl"]),
            tray_width_mm=float(fid_raw["tray_width_mm"]),
            tray_height_mm=float(fid_raw["tray_height_mm"]),
            dictionary_name=fid_raw["dictionary_name"],
            tag_margin_mm=float(fid_raw["tag_margin_mm"]),
        )
        if fid_raw
        else None
    )

    pockets: dict[str, PocketSpec] = {}
    mask_caches = {}
    for pid, raw in manifest["pockets"].items():
        poly = tuple((int(pt[0]), int(pt[1])) for pt in raw["polygon_px"])
        pockets[pid] = PocketSpec(pid, poly, raw.get("tool_sku"), bool(raw.get("required", True)))
        mask_caches[pid] = build_pocket_mask_cache(
            pid, (h, w), poly, cfg["core_erode_px"], cfg["ring_dilate_px"], px_per_mm,
        )

    calibrations = {
        pid: PocketCalibration(
            pocket_id=pid,
            empty_noise_coverage_p99=float(raw["empty_noise_coverage_p99"]),
            empty_largest_cc_p99=float(raw["empty_largest_cc_p99"]),
            occupied_coverage_mean=float(raw["occupied_coverage_mean"]),
            occupied_coverage_min=float(raw["occupied_coverage_min"]),
            occupied_coverage_max=float(raw["occupied_coverage_max"]),
            occupied_length_mm=float(raw["occupied_length_mm"]),
            occupied_width_mm=float(raw["occupied_width_mm"]),
            occupied_angle_deg=float(raw["occupied_angle_deg"]),
            occupied_axis_stability=float(raw["occupied_axis_stability"]),
            occupied_hog_signature=tuple(float(v) for v in raw["occupied_hog_signature"]),
            occupied_profile_x=tuple(float(v) for v in raw["occupied_profile_x"]),
            occupied_profile_y=tuple(float(v) for v in raw["occupied_profile_y"]),
            empty_frame_count=int(raw["empty_frame_count"]),
            occupied_frame_count=int(raw["occupied_frame_count"]),
        )
        for pid, raw in manifest["calibrations"].items()
    }
    material_refs = {
        pid: MaterialReference(
            pocket_id=pid,
            backend_name=raw["backend_name"],
            global_prototypes=tuple(tuple(float(v) for v in row) for row in raw["global_prototypes"]),
            patch_prototypes=tuple(
                tuple(tuple(float(v) for v in col) for col in mat) for mat in raw["patch_prototypes"]
            ),
            min_intra_cosine=float(raw["min_intra_cosine"]),
        )
        for pid, raw in manifest.get("material_references", {}).items()
    }

    return TrayProfileV2(
        tray_id=manifest["tray_id"],
        storage_mode=StorageMode(manifest["storage_mode"]),
        rectified_size_wh=(w, h),
        px_per_mm=px_per_mm,
        baseline_bgr=baseline_bgr,
        noise_threshold_lab=noise_threshold,
        stable_bg_mask=stable_bg_mask,
        pockets=pockets,
        calibrations=calibrations,
        fiducial_spec=fid_spec,
        camera_calibration=cam_cal,
        calibration_status=manifest.get("calibration_status", "EXPERIMENTAL_LOW_SAMPLE"),
        baseline_lab_f32=to_lab_f32(baseline_bgr),
        baseline_grad_f32=compute_grad_magnitude(baseline_bgr),
        mask_caches=mask_caches,
        material_references=material_refs,
    )


def list_saved_profiles_v2(profiles_root: Path | str) -> list[dict]:
    root = Path(profiles_root)
    if not root.is_dir():
        return []
    summaries = []
    for folder in sorted(root.iterdir()):
        json_path = folder / "profile.json"
        if not folder.is_dir() or not json_path.is_file() or not (folder / "arrays.npz").is_file():
            continue
        try:
            manifest = json.loads(json_path.read_text(encoding="utf-8"))
            if manifest.get("schema_version") != SCHEMA_VERSION:
                continue
            summaries.append({
                "tray_id": manifest["tray_id"],
                "storage_mode": manifest["storage_mode"],
                "calibration_status": manifest.get("calibration_status", "EXPERIMENTAL_LOW_SAMPLE"),
                "rectified_size_wh": manifest["rectified_size_wh"],
                "px_per_mm": manifest["px_per_mm"],
                "pocket_count": len(manifest["pockets"]),
                "has_fiducial": manifest.get("fiducial_spec") is not None,
                "has_material_refs": bool(manifest.get("material_references")),
            })
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            continue
    return summaries
