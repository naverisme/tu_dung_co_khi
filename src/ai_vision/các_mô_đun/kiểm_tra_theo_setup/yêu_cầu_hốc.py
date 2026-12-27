"""Separate permitted occupancy from whether a valid tool reference exists."""


def yêu_cầu_hốc(pockets: dict, templates: dict, configured: dict) -> dict:
    if set(configured) - set(pockets):
        raise ValueError("Pocket requirement references an unknown pocket.")
    allowed = {"REQUIRED", "OPTIONAL", "MUST_BE_EMPTY", "UNREGISTERED"}
    result = {}
    for key in pockets:
        item = configured.get(key, {})
        mode = item.get("mode", "REQUIRED" if key in templates else "UNREGISTERED")
        if mode not in allowed:
            raise ValueError(f"Invalid occupancy mode for {key}.")
        if mode == "MUST_BE_EMPTY" and key in templates:
            raise ValueError(f"Empty-only pocket {key} has an occupied setup reference.")
        complete = mode == "MUST_BE_EMPTY" or (mode in ("REQUIRED", "OPTIONAL") and key in templates)
        result[key] = {"mode": mode, "tool_id": item.get("tool_id"),
                       "has_reference": key in templates, "setup_complete": complete}
    return result
