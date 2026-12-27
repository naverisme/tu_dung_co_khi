"""Store and reload setup arrays without pickle; JSON keeps policy and provenance."""

from dataclasses import asdict
import hashlib
import json
from pathlib import Path

import numpy as np

from ..các_mô_đun.kiểm_tra_theo_setup.hồ_sơ_setup import HồSơSetup, MẫuVậtTheoHốc, góc_và_độ_ổn_định
from ..các_mô_đun.tách_nền_khay.chênh_lệch_cố_định import MẫuNềnCốĐịnh
from ..các_mô_đun.trích_xuất_hình_học import đo_phủ_kích_thước


def lưu_setup(setup: HồSơSetup, thư_mục: Path) -> None:
    thư_mục.mkdir(parents=True, exist_ok=True)
    arrays = {"baseline": setup.nền.ảnh_nền, "threshold": setup.nền.ngưỡng, "stable": setup.nền.mask_ổn_định}
    pockets = []
    for index, (key, mask) in enumerate(setup.masks_hốc.items()):
        array_key = f"pocket_{index}"
        arrays[array_key] = mask
        entry = {"id": key, "mask_key": array_key, "reference": None}
        if key in setup.mẫu_vật:
            reference = setup.mẫu_vật[key]
            arrays[f"core_{index}"] = reference.mask_lõi
            entry["reference"] = {"core_key": f"core_{index}", "measurement": asdict(reference.số_đo),
                                  "saturation_fraction": reference.tỷ_lệ_bão_hòa}
        pockets.append(entry)
    path = thư_mục / "setup_arrays.npz"
    np.savez_compressed(path, **arrays)
    manifest = {"schema_version": "vision_setup.v1", "setup_id": setup.id_setup,
                "tray_id": setup.id_setup,
                "array_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "empty_sample_count": setup.nền.số_ảnh_trống, "occupied_sample_count": 1,
                "occupied_frame_sha256": setup.mã_ảnh_setup_có_vật,
                "policy": setup.chính_sách, "pockets": pockets,
                "status": "PROVISIONAL_NOT_CALIBRATED"}
    (thư_mục / "setup.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def đọc_setup(thư_mục: Path) -> HồSơSetup:
    manifest = json.loads((thư_mục / "setup.json").read_text(encoding="utf-8"))
    if manifest.get("tray_id", manifest.get("setup_id")) != manifest.get("setup_id"):
        raise ValueError("Tray ID and setup ID do not match in the saved profile.")
    path = thư_mục / "setup_arrays.npz"
    if manifest.get("schema_version") != "vision_setup.v1" or hashlib.sha256(path.read_bytes()).hexdigest() != manifest["array_sha256"]:
        raise ValueError("Unsupported or corrupted setup artifacts.")
    with np.load(path, allow_pickle=False) as data:
        baseline, threshold, stable = (data[key].copy() for key in ("baseline", "threshold", "stable"))
        if (baseline.dtype != np.uint8 or baseline.ndim != 3 or baseline.shape[2] != 3
                or threshold.shape != baseline.shape[:2] or not np.all(np.isfinite(threshold))
                or np.any(threshold <= 0) or stable.shape != threshold.shape or not np.any(stable)
                or stable.dtype != np.uint8 or not np.isin(stable, (0, 255)).all()
                or not isinstance(manifest["empty_sample_count"], int) or manifest["empty_sample_count"] < 1):
            raise ValueError("Invalid setup array geometry or thresholds.")
        background = MẫuNềnCốĐịnh(baseline, threshold, stable, manifest["empty_sample_count"])
        pockets, templates = {}, {}
        union = np.zeros(threshold.shape, np.uint8)
        for row in manifest["pockets"]:
            key = row["id"]
            mask = data[row["mask_key"]].copy()
            if (not isinstance(key, str) or not key or key in pockets or mask.shape != threshold.shape
                    or mask.dtype != np.uint8 or not np.any(mask) or not np.isin(mask, (0, 255)).all()
                    or np.any((union > 0) & (mask > 0))):
                raise ValueError("Invalid or duplicate pocket in setup.")
            union = np.bitwise_or(union, mask)
            pockets[key] = mask
            ref = row["reference"]
            if ref is not None:
                core = data[ref["core_key"]].copy()
                if core.dtype != np.uint8 or core.shape != mask.shape or not np.isin(core, (0, 255)).all():
                    raise ValueError("Invalid reference core mask.")
                measurement = đo_phủ_kích_thước(core, mask, ref["measurement"]["phân_vị_bỏ_mỗi_đuôi"])
                if not measurement.pixel_vật or measurement.chạm_biên_ảnh:
                    raise ValueError("Invalid setup object core.")
                angle, stability = góc_và_độ_ổn_định(core)
                templates[key] = MẫuVậtTheoHốc(key, core, measurement, angle, stability, ref["saturation_fraction"])
    if not pockets:
        raise ValueError("A setup must contain at least one registered pocket.")
    return HồSơSetup(manifest["setup_id"], background, pockets, templates,
                     manifest["occupied_frame_sha256"], manifest["policy"])
