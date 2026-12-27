"""Optional typed AI contract; shadow predictions never override inspection verdicts."""

from dataclasses import asdict, dataclass
from time import perf_counter
from typing import Protocol

import cv2
import numpy as np


@dataclass(frozen=True)
class YêuCầuAI:
    id_vùng: str
    bbox_xywh: tuple[int, int, int, int]
    ảnh: np.ndarray
    lý_do: str


@dataclass(frozen=True)
class DựĐoánAI:
    id_vùng: str
    nhãn: str | None
    điểm: float


class BộNhậnDạngAI(Protocol):
    model_id: str

    def predict_batch(self, requests: list[YêuCầuAI]) -> list[DựĐoánAI]: ...


def chọn_vùng_ai(result, pockets: dict, padding: float) -> list[YêuCầuAI]:
    if not np.isfinite(padding) or not 0 <= padding <= 1:
        raise ValueError("AI padding must be a fraction in [0,1].")
    report = result.báo_cáo
    if not report["quality"]["đạt"]:
        return []
    height, width = result.ảnh_đã_căn.shape[:2]
    candidates = report.get("candidate_regions", {})
    requests = []

    def add(key, boxes, reason):
        x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
        x1, y1 = max(b[0] + b[2] for b in boxes), max(b[1] + b[3] for b in boxes)
        margin = int(np.ceil(max(x1 - x0, y1 - y0) * padding))
        x0, y0, x1, y1 = max(0, x0 - margin), max(0, y0 - margin), min(width, x1 + margin), min(height, y1 + margin)
        crop = result.ảnh_đã_căn[y0:y1, x0:x1].copy()
        crop.flags.writeable = False
        requests.append(YêuCầuAI(key, (x0, y0, x1 - x0, y1 - y0), crop, reason))

    for row in report["pockets"]:
        key = row["pocket_id"]
        if row["state"] == "CAN_XAC_NHAN_ANH" or not report.get("quality_by_pocket", {}).get(key, {"đạt": True})["đạt"]:
            continue
        raw_change = row.get("region_evidence", {}).get("raw_inside_pixels", 0)
        if row["state"] == "TRONG" and raw_change == 0:
            continue
        boxes = [cv2.boundingRect(pockets[key])]
        ids = row.get("candidate_ids", []) + ([row["candidate_id"]] if row.get("candidate_id") else [])
        boxes += [candidates[item] for item in ids if item in candidates]
        add(key, boxes, "SMALL_CHANGE_RECHECK" if row["state"] == "TRONG" else "NONEMPTY_OR_UNCERTAIN")
    for key in report.get("unassigned_candidates", []):
        if key in candidates:
            add("unassigned:" + key, [candidates[key]], "OUTSIDE_REGISTERED_POCKETS")
    return requests


def chạy_ai_quan_sát(result, pockets: dict, policy: dict, adapter: BộNhậnDạngAI | None) -> dict:
    start = perf_counter()
    base = {"mode": "SHADOW_ONLY", "used_for_verdict": False, "predictions": [], "requests": []}
    if not policy["enabled"]:
        return {**base, "status": "DISABLED", "elapsed_ms": 0.0}
    if not result.báo_cáo["quality"]["đạt"]:
        return {**base, "status": "SKIPPED_BAD_IMAGE", "elapsed_ms": 0.0}
    if adapter is None:
        return {**base, "status": "NO_MODEL_CONFIGURED", "elapsed_ms": 0.0}
    requests = chọn_vùng_ai(result, pockets, policy["roi_padding_fraction"])
    base["requests"] = [{"id": r.id_vùng, "bbox_xywh": list(r.bbox_xywh), "reason": r.lý_do} for r in requests]
    if not requests:
        return {**base, "status": "SKIPPED_NO_ELIGIBLE_REGION", "elapsed_ms": (perf_counter() - start) * 1000}
    try:
        base["model_id"] = adapter.model_id
        predictions = adapter.predict_batch(requests)
        ids = [p.id_vùng for p in predictions]
        if (not isinstance(adapter.model_id, str) or not adapter.model_id
                or len(ids) != len(set(ids)) or set(ids) != {r.id_vùng for r in requests}
                or any(not np.isfinite(p.điểm) or not 0 <= p.điểm <= 1
                       or (p.nhãn is not None and not isinstance(p.nhãn, str)) for p in predictions)):
            raise ValueError("Invalid AI output contract.")
        base.update({"status": "OBSERVED", "predictions": [asdict(p) for p in predictions]})
    except Exception as error:
        base.update({"status": "ADAPTER_ERROR", "error_type": type(error).__name__, "detail": str(error)})
    base["elapsed_ms"] = (perf_counter() - start) * 1000
    base["hard_timeout_enforced"] = False
    return base
