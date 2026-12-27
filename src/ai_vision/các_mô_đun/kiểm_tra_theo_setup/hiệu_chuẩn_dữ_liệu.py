"""Dataset audit and descriptive repeatability, never automatic policy approval."""

import numpy as np


def phân_tích_bộ_dữ_liệu(rows: list[dict], tolerance: dict) -> dict:
    required_limits = ("width_tolerance", "height_tolerance", "center_tolerance")
    if any(key not in tolerance or not np.isfinite(tolerance[key]) or tolerance[key] <= 0
           for key in required_limits):
        raise ValueError("Explicit positive business tolerances are required.")
    if not rows:
        raise ValueError("No labelled measurements provided.")
    seen = set()
    train_sessions, test_sessions, train_hashes, test_hashes = set(), set(), set(), set()
    groups = {}
    rejected, accepted = [], []
    for row in rows:
        identity = (row["profile_revision"], row["pocket_id"])
        unique = (row["capture_id"], row["pocket_id"])
        if unique in seen:
            raise ValueError("Duplicate capture/pocket measurements are not independent.")
        seen.add(unique)
        if row["split"] not in ("calibration", "evaluation") or row["origin"] not in ("REAL_CAPTURE", "SYNTHETIC"):
            raise ValueError("Explicit split and origin are required.")
        if row["label"] not in ("CORRECT", "MISPLACED", "WRONG_SIZE", "WRONG_OBJECT", "EMPTY"):
            raise ValueError("Unsupported ground-truth label.")
        sessions, hashes = ((train_sessions, train_hashes) if row["split"] == "calibration"
                            else (test_sessions, test_hashes))
        sessions.add(row["session_id"])
        hashes.add(row["source_sha256"])
        if not row.get("measurable", False):
            rejected.append({"capture_id": row["capture_id"], "pocket_id": row["pocket_id"], "reason": "UNMEASURABLE"})
            continue
        values = np.asarray([row[key] for key in ("width_ratio", "height_ratio", "center_dx", "center_dy")], float)
        if not np.isfinite(values).all():
            raise ValueError("Finite measurements required.")
        accepted.append(row)
        if row["split"] == "calibration" and row["label"] == "CORRECT":
            groups.setdefault(identity, []).append(row)
    if train_sessions & test_sessions or train_hashes & test_hashes:
        raise ValueError("Dataset leakage: calibration and evaluation share a session or source image.")
    repeatability = []
    for (revision, pocket), samples in groups.items():
        real = [row for row in samples if row["origin"] == "REAL_CAPTURE"]
        independent = len({row["source_sha256"] for row in real})
        values = np.array([[s[key] for key in ("width_ratio", "height_ratio", "center_dx", "center_dy")]
                           for s in samples])
        center = np.median(values, axis=0)
        p95 = np.percentile(np.abs(values - center), 95, axis=0)
        limits = np.array([tolerance["width_tolerance"], tolerance["height_tolerance"],
                           tolerance["center_tolerance"], tolerance["center_tolerance"]])
        repeatability.append({"profile_revision": revision, "pocket_id": pocket,
            "samples": len(samples), "independent_real_sources": independent,
            "median": center.tolist(), "empirical_abs_deviation_p95": p95.tolist(),
            "observed_noise_to_tolerance": (p95 / limits).tolist(),
            "status": "DESCRIPTIVE_ONLY" if independent >= 3 else "INSUFFICIENT_REAL_REPEATS",
            "is_confidence_interval": False})
    confusion = {}
    for row in accepted:
        if row["split"] == "evaluation":
            key = f"{row['label']} -> {row.get('predicted_state', 'UNKNOWN')}"
            confusion[key] = confusion.get(key, 0) + 1
    return {"schema_version": "vision_dataset_audit.v1", "production_ready": False,
            "policy_modified": False, "business_tolerances": tolerance,
            "repeatability": repeatability, "evaluation_confusion": confusion,
            "unmeasurable_samples": rejected, "total_rows": len(rows),
            "notes": ["Synthetic variants are robustness tests, not independent camera repeats.",
                      "Small-sample empirical p95 is not a production accuracy guarantee."]}
