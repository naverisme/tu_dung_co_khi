"""Summarize labelled correct repeats; never turn observed noise into acceptance limits."""

import numpy as np


def đo_độ_lặp_lại(samples: list[dict], origin: str) -> dict:
    """Input measurements must be from one pocket, setup and known-correct state."""
    if len(samples) < 3:
        raise ValueError("At least three labelled correct repeats required for a descriptive summary.")
    keys = ("width_ratio", "height_ratio", "center_dx", "center_dy", "angle_delta")
    identities = {(s["setup_id"], s["pocket_id"]) for s in samples}
    if len(identities) != 1 or any(s.get("label") != "CORRECT" for s in samples):
        raise ValueError("Do not mix pockets, setups or unlabelled/incorrect samples.")
    if len({s["capture_id"] for s in samples}) != len(samples):
        raise ValueError("Duplicate captures are not independent repeat measurements.")
    values = np.array([[s[key] for key in keys] for s in samples], dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("Finite measurements required.")
    center = np.median(values, axis=0)
    deviations = np.percentile(np.abs(values - center), 95, axis=0)
    setup_id, pocket_id = next(iter(identities))
    return {"setup_id": setup_id, "pocket_id": pocket_id, "sample_count": len(samples),
            "data_origin": origin, "status": "DESCRIPTIVE_ONLY_NOT_CALIBRATED",
            "median": dict(zip(keys, center.tolist())),
            "empirical_abs_deviation_p95": dict(zip(keys, deviations.tolist())),
            "acceptance_limits_modified": False, "production_verified": False}
