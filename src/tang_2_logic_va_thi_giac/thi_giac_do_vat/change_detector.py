"""Fast ROI-based direct before-vs-after diff detector using cached masks & 1-pass LAB."""

import cv2
import numpy as np

from .pocket_evaluator import (
    DEFAULT_POCKET_POLICY,
    build_pocket_mask_cache,
    compensate_illumination_lab,
    compute_grad_magnitude,
    to_lab_f32,
)
from src.dung_chung.types import StaticPocketDiff, TrayProfileV2

DEFAULT_CHANGE_POLICY = {
    "pixel_lab_threshold": 20.0,
    "swap_changed_ratio": 0.10,
    "swap_lab_p90": 24.0,
    "swap_grad_l1": 12.0,
    "core_erode_px": DEFAULT_POCKET_POLICY["core_erode_px"],
    "ring_dilate_px": DEFAULT_POCKET_POLICY["ring_dilate_px"],
    "illumination_gain_bounds": DEFAULT_POCKET_POLICY["illumination_gain_bounds"],
    "max_l_offset": DEFAULT_POCKET_POLICY["max_l_offset"],
    "max_chroma_shift": DEFAULT_POCKET_POLICY["max_chroma_shift"],
}


def compare_before_after_pockets(
    profile: TrayProfileV2,
    before_rect_bgr: np.ndarray,
    after_rect_bgr: np.ndarray,
    policy: dict | None = None,
    before_lab: np.ndarray | None = None,
    after_lab: np.ndarray | None = None,
) -> dict[str, StaticPocketDiff]:
    """Compare aligned before/after frames strictly inside each cached pocket core ROI."""
    cfg = {**DEFAULT_CHANGE_POLICY, **(policy or {})}
    if before_rect_bgr.shape != after_rect_bgr.shape:
        raise ValueError("Before and after frames must have identical rectified geometry.")
    h, w = before_rect_bgr.shape[:2]
    b_lab = before_lab if before_lab is not None else to_lab_f32(before_rect_bgr)
    a_lab = after_lab if after_lab is not None else to_lab_f32(after_rect_bgr)
    after_corr, _ = compensate_illumination_lab(b_lab, a_lab, profile.stable_bg_mask > 0, cfg)
    open_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    results: dict[str, StaticPocketDiff] = {}
    for pid, spec in profile.pockets.items():
        cache = profile.mask_caches.get(pid) or build_pocket_mask_cache(
            pid, (h, w), spec.polygon_px, cfg["core_erode_px"], cfg["ring_dilate_px"], profile.px_per_mm,
        )
        x, y, rw, rh = cache.roi_xywh
        roi_core = cache.core_roi > 0
        if not np.any(roi_core):
            results[pid] = StaticPocketDiff(pid, 0.0, 0.0, 0.0, False)
            continue
        delta = np.linalg.norm(b_lab[y:y + rh, x:x + rw] - after_corr[y:y + rh, x:x + rw], axis=2)
        lab_p90 = float(np.percentile(delta[roi_core], 90))
        changed_bin = np.where((delta > cfg["pixel_lab_threshold"]) & roi_core, 255, 0).astype(np.uint8)
        changed_clean = cv2.morphologyEx(changed_bin, cv2.MORPH_OPEN, open_k)
        changed_ratio = float(np.count_nonzero(changed_clean) / max(1, int(np.count_nonzero(roi_core))))

        g_before = compute_grad_magnitude(before_rect_bgr[y:y + rh, x:x + rw])
        g_after = compute_grad_magnitude(after_rect_bgr[y:y + rh, x:x + rw])
        grad_l1 = float(np.mean(np.abs(g_before[roi_core] - g_after[roi_core])))

        suspected = (
            changed_ratio >= cfg["swap_changed_ratio"]
            or (lab_p90 >= cfg["swap_lab_p90"] and grad_l1 >= cfg["swap_grad_l1"])
        )
        results[pid] = StaticPocketDiff(pid, lab_p90, grad_l1, changed_ratio, bool(suspected))
    return results
