"""Output policy lives outside inspection: compact JSON or explicit diagnostics."""

import json
from pathlib import Path
from time import perf_counter

import cv2

from ..trình_bày.vẽ_kiểm_tra_setup import vẽ_kiểm_tra_setup


def xuất_kiểm_tra(result, pockets: dict, destination: Path, name: str) -> dict:
    destination.mkdir(parents=True, exist_ok=True)
    mode = result.báo_cáo["execution"]["output_mode"]
    if mode == "van_hanh" and any(path.suffix.lower() in (".png", ".jpg", ".jpeg") for path in destination.iterdir()):
        raise ValueError("Operational export requires a destination without stale diagnostic images.")
    image_bytes = 0
    start = perf_counter()
    if mode == "chan_doan":
        images = {"inspection.png": vẽ_kiểm_tra_setup(result, pockets, name),
                  "core.png": result.mask_lõi, "valid.png": result.mask_hợp_lệ}
        if result.mask_thô is not None:
            images["raw.png"] = result.mask_thô
        if result.ảnh_đã_bù is not None:
            images["corrected.png"] = result.ảnh_đã_bù
        for filename, image in images.items():
            path = destination / filename
            if not cv2.imwrite(str(path), image):
                raise RuntimeError(f"Could not write diagnostic image {path}")
            image_bytes += path.stat().st_size
    image_ms = (perf_counter() - start) * 1000
    start = perf_counter()
    payload = json.dumps(result.báo_cáo, ensure_ascii=False, indent=2).encode("utf-8")
    json_serialize_ms = (perf_counter() - start) * 1000
    start = perf_counter()
    (destination / "result.json").write_bytes(payload)
    return {"json_serialize_ms": json_serialize_ms, "json_write_ms": (perf_counter() - start) * 1000,
            "image_render_and_write_ms": image_ms, "json_bytes": len(payload),
            "image_bytes": image_bytes, "mode": mode}
