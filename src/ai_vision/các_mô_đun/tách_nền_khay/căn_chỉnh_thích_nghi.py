"""Bounded ECC stages, held-out verification and explicit uncertain outcomes."""

from time import perf_counter

import cv2
import numpy as np

from .đánh_giá_căn_chỉnh import chia_nền_kiểm_chứng, đánh_giá_warp, khoảng_cách_warp


DEFAULT_OPTIONS = {
    "stage_iterations": 5, "maximum_iterations": 30, "epsilon": 1e-5,
    "maximum_elapsed_ms": 1800., "maximum_stable_corner_shift_px": .5,
    "minimum_support_pixels": 256, "minimum_gray_std": 2.,
    "minimum_supported_regions": 2, "minimum_valid_support_fraction": .98,
    "minimum_support_spread_fraction": .12,
}


def _options(overrides: dict | None) -> dict:
    supplied = overrides or {}
    if set(supplied) - set(DEFAULT_OPTIONS):
        raise ValueError("Unknown adaptive ECC option.")
    options = {**DEFAULT_OPTIONS, **supplied}
    for key in ("stage_iterations", "maximum_iterations", "minimum_support_pixels", "minimum_supported_regions"):
        if type(options[key]) is not int or options[key] < 1:
            raise ValueError("Adaptive ECC integer options must be positive.")
    if options["maximum_iterations"] < options["stage_iterations"] or options["minimum_supported_regions"] > 4:
        raise ValueError("Invalid adaptive ECC stage/region budget.")
    for key in set(options) - {"stage_iterations", "maximum_iterations", "minimum_support_pixels", "minimum_supported_regions"}:
        if (type(options[key]) not in (int, float)
                or not np.isfinite(options[key]) or options[key] <= 0):
            raise ValueError("Adaptive ECC options must be finite and positive.")
    if max(options["minimum_valid_support_fraction"], options["minimum_support_spread_fraction"]) > 1:
        raise ValueError("Adaptive ECC fractions must be at most one.")
    return options


def ecc_thích_nghi(base: np.ndarray, current: np.ndarray, stable_mask: np.ndarray | None,
                   overrides: dict | None = None, quality_policy: dict | None = None,
                   minimum_region_correlation: float = .8) -> tuple[float, np.ndarray, dict]:
    options = _options(overrides)
    quality = quality_policy or {}
    minimum = quality.get("minimum_ecc", .9)
    if not np.isfinite(minimum) or not 0 < minimum <= 1 or not 0 < minimum_region_correlation <= 1:
        raise ValueError("Invalid adaptive ECC correlation limits.")
    started = perf_counter()
    mask = np.full(base.shape, 255, np.uint8) if stable_mask is None else stable_mask
    fit, held = chia_nền_kiểm_chứng(mask)
    warp = np.eye(2, 3, dtype=np.float32)
    stages, best, previous = [], None, None
    verified, reason, budget = False, "ITERATION_BUDGET_EXHAUSTED", 0
    if not np.any(fit) or np.count_nonzero(held) < options["minimum_support_pixels"]:
        return 0., warp, {"verified": False, "stop_reason": "INSUFFICIENT_BACKGROUND_SUPPORT", "stages": []}
    while budget < options["maximum_iterations"]:
        if stages and (perf_counter() - started) * 1000 >= options["maximum_elapsed_ms"]:
            reason = "TIME_BUDGET_EXHAUSTED"
            break
        iterations = min(options["stage_iterations"], options["maximum_iterations"] - budget)
        stage_started = perf_counter()
        try:
            score, candidate = cv2.findTransformECC(base, current, warp.copy(), cv2.MOTION_EUCLIDEAN,
                (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, iterations, options["epsilon"]), inputMask=fit)
        except cv2.error:
            reason = "ECC_STAGE_FAILED"
            break
        budget += iterations
        if not np.isfinite(score) or not np.isfinite(candidate).all():
            reason = "NONFINITE_OPTIMIZER_RESULT"
            break
        verification = đánh_giá_warp(base, current, held, candidate, options, minimum, minimum_region_correlation)
        h, w = base.shape
        translation = max(abs(float(candidate[0, 2])) / w, abs(float(candidate[1, 2])) / h)
        rotation = abs(float(np.degrees(np.arctan2(candidate[1, 0], candidate[0, 0]))))
        valid = (verification["accepted"] and np.isfinite(score) and score >= minimum
                 and translation <= quality.get("maximum_translation_over_image", .03)
                 and rotation <= quality.get("maximum_alignment_rotation_degrees", 3.))
        shift = khoảng_cách_warp(previous["warp"], candidate, base.shape) if previous is not None else None
        entry = {"optimizer_score": float(score), "warp": candidate.copy(), "verification": verification,
                 "accepted": bool(valid), "stage": len(stages) + 1}
        stages.append({"stage": entry["stage"], "iteration_budget": budget,
            "stage_ms": (perf_counter() - stage_started) * 1000, "optimizer_score": float(score),
            "verification": verification, "geometry_within_policy": bool(
                translation <= quality.get("maximum_translation_over_image", .03)
                and rotation <= quality.get("maximum_alignment_rotation_degrees", 3.)),
            "maximum_corner_shift_from_previous_px": shift, "accepted": bool(valid)})
        if valid and (best is None or verification["correlation"] > best["verification"]["correlation"]):
            best = entry
        if (valid and previous is not None and previous["accepted"]
                and shift <= options["maximum_stable_corner_shift_px"]
                and khoảng_cách_warp(best["warp"], candidate, base.shape) <= options["maximum_stable_corner_shift_px"]):
            verified, reason = True, "STABLE_VERIFIED_SOLUTION"
            break
        previous, warp = entry, candidate.copy()
    selected = best or previous
    final_warp = selected["warp"] if selected is not None else np.eye(2, 3, dtype=np.float32)
    # Both the optimizer's original score and independent held-out score must
    # meet the unchanged quality threshold. Never replace a low optimizer score
    # with a higher verification value to manufacture an acceptance.
    correlation = min(selected["optimizer_score"], selected["verification"]["correlation"] or 0.) if selected else 0.
    return correlation, final_warp, {"verified": verified, "stop_reason": reason,
        "selected_stage": selected["stage"] if selected else None, "selected_warp": final_warp.tolist(),
        "iteration_budget_used": budget, "iteration_count_is_upper_bound": True,
        "elapsed_ms": (perf_counter() - started) * 1000, "options": options,
        "optimizer_score": selected["optimizer_score"] if selected else None,
        "verification": selected["verification"] if selected else None,
        "fit_pixels": int(np.count_nonzero(fit)), "held_out_pixels": int(np.count_nonzero(held)),
        "stages": stages}
