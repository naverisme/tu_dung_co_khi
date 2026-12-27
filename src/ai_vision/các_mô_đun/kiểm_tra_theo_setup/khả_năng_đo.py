"""Describe task observability without manufacturing confidence probabilities."""


def khả_năng_đo(quality: dict, local: dict | None = None) -> dict:
    reasons = list(quality.get("lý_do", ())) + list((local or {}).get("lý_do", ()))
    if not quality.get("đạt") or local is not None and not local.get("đạt"):
        return {"presence": "UNCONFIRMED", "coarse_position": "UNCONFIRMED",
                "coverage_size": "UNMEASURABLE", "fine_size": "NOT_CALIBRATED",
                "identity": "NO_VALIDATED_MODEL", "reasons": reasons}
    soft = "FOCUS_POSSIBLY_SOFT" in quality.get("cảnh_báo", ())
    return {"presence": "CHANGE_EVIDENCE_ONLY", "coarse_position": "EXPERIMENTAL",
            "coverage_size": "REVIEW_SOFT_FOCUS" if soft else "EXPERIMENTAL",
            "fine_size": "NOT_CALIBRATED", "identity": "NO_VALIDATED_MODEL",
            "reasons": ["FOCUS_POSSIBLY_SOFT"] if soft else []}
