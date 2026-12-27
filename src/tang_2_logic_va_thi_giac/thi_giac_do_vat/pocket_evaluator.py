"""Per-pocket core/ring evaluator with cached ROI masks, shadow filter, and FOD scanner."""

from time import perf_counter
from typing import Sequence

import cv2
import numpy as np

from src.dung_chung.types import (
    CameraCalibration,
    FiducialSpec,
    FodDetection,
    PocketCalibration,
    PocketMaskCache,
    PocketMeasurement,
    PocketSpec,
    PocketState,
    StorageMode,
    TrayInspectionV2,
    TrayProfileV2,
)

DEFAULT_POCKET_POLICY = {
    "lab_threshold_floor": 22.0,
    "noise_multiplier": 3.5,
    "core_erode_px": 3,
    "ring_dilate_px": 10,
    "empty_coverage_floor": 0.015,
    "empty_cc_floor_px": 24,
    "occupied_coverage_floor": 0.05,
    "max_ring_spillover": 0.18,
    "min_spillover_ring_coverage": 0.05,
    "max_outside_mm": 4.0,
    "length_tolerance_ratio": 0.16,
    "width_tolerance_ratio": 0.22,
    "max_angle_delta_deg": 15.0,
    "min_axis_stability": 1.35,
    "min_hog_cosine_sim": 0.65,
    "max_profile_l1_dist": 0.38,
    "min_fod_area_mm2": 25.0,
    "min_fod_area_px": 60,
    "illumination_gain_bounds": (0.65, 1.55),
    "max_l_offset": 45.0,
    "max_chroma_shift": 22.0,
    "max_bg_p90_lab": 18.0,
    "shadow_rejection_enabled": True,
    "shadow_min_l_drop": 8.0,
    "shadow_max_chroma_delta": 10.0,
    "shadow_max_grad_increase": 18.0,
}


def to_lab_f32(image_bgr: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)


def compute_grad_magnitude(bgr: np.ndarray) -> np.ndarray:
    """Single shared Sobel gradient magnitude helper for V2 modules."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    return np.hypot(gx, gy)


def compensate_illumination_lab(
    base_lab: np.ndarray,
    curr_lab: np.ndarray,
    stable_mask_bool: np.ndarray,
    policy: dict,
) -> tuple[np.ndarray, list[str]]:
    """Robustly align L gain/offset and a/b median shift using stable background pixels."""
    reasons: list[str] = []
    if int(np.count_nonzero(stable_mask_bool)) < 64:
        return curr_lab.copy(), ["INSUFFICIENT_STABLE_BACKGROUND"]
    base_l = base_lab[:, :, 0][stable_mask_bool]
    curr_l = curr_lab[:, :, 0][stable_mask_bool]
    base_med = float(np.median(base_l))
    curr_med = float(np.median(curr_l))
    base_iqr = float(np.percentile(base_l, 75) - np.percentile(base_l, 25))
    curr_iqr = float(np.percentile(curr_l, 75) - np.percentile(curr_l, 25))
    gain = (base_iqr / curr_iqr) if (base_iqr >= 6.0 and curr_iqr >= 6.0) else 1.0
    low_g, high_g = policy["illumination_gain_bounds"]
    if not np.isfinite(gain) or not (low_g <= gain <= high_g):
        reasons.append("ILLUMINATION_GAIN_OUT_OF_BOUNDS")
        gain = float(np.clip(gain if np.isfinite(gain) else 1.0, low_g, high_g))
    l_offset = base_med - gain * curr_med
    if abs(l_offset) > policy["max_l_offset"]:
        reasons.append("ILLUMINATION_OFFSET_TOO_LARGE")
    da = float(np.median(base_lab[:, :, 1][stable_mask_bool]) - np.median(curr_lab[:, :, 1][stable_mask_bool]))
    db = float(np.median(base_lab[:, :, 2][stable_mask_bool]) - np.median(curr_lab[:, :, 2][stable_mask_bool]))
    if max(abs(da), abs(db)) > policy["max_chroma_shift"]:
        reasons.append("CHROMA_SHIFT_TOO_LARGE")
    corrected = curr_lab.copy()
    corrected[:, :, 0] = np.clip(curr_lab[:, :, 0] * gain + l_offset, 0.0, 255.0)
    corrected[:, :, 1] = np.clip(curr_lab[:, :, 1] + da, 0.0, 255.0)
    corrected[:, :, 2] = np.clip(curr_lab[:, :, 2] + db, 0.0, 255.0)
    return corrected, reasons


def build_pocket_mask_cache(
    pocket_id: str,
    shape_hw: tuple[int, int],
    polygon_px: tuple[tuple[int, int], ...],
    core_erode_px: int,
    ring_dilate_px: int,
    px_per_mm: float,
) -> PocketMaskCache:
    """Precompute tight ROI masks and exact Euclidean distance-to-rim map once per profile."""
    height, width = shape_hw
    pocket_full = np.zeros((height, width), dtype=np.uint8)
    pts = np.asarray(polygon_px, dtype=np.int32).reshape((-1, 1, 2))
    cv2.fillPoly(pocket_full, [pts], 255)
    if not np.any(pocket_full):
        raise ValueError(f"Pocket '{pocket_id}' polygon produced an empty mask.")
    erode_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * core_erode_px + 1, 2 * core_erode_px + 1))
    dilate_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * ring_dilate_px + 1, 2 * ring_dilate_px + 1))
    core_full = cv2.erode(pocket_full, erode_k)
    if not np.any(core_full):
        core_full = pocket_full.copy()
    ring_full = cv2.subtract(cv2.dilate(pocket_full, dilate_k), pocket_full)
    union = cv2.bitwise_or(pocket_full, ring_full)
    x, y, rw, rh = cv2.boundingRect(union)
    pocket_roi = pocket_full[y:y + rh, x:x + rw].copy()
    core_roi = core_full[y:y + rh, x:x + rw].copy()
    ring_roi = ring_full[y:y + rh, x:x + rw].copy()
    dist_mm_roi = (
        cv2.distanceTransform((pocket_roi == 0).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        / max(1e-6, px_per_mm)
    ).astype(np.float32)
    return PocketMaskCache(
        pocket_id=pocket_id,
        roi_xywh=(x, y, rw, rh),
        pocket_roi=pocket_roi,
        core_roi=core_roi,
        ring_roi=ring_roi,
        outside_dist_mm_roi=dist_mm_roi,
    )


def _pca_orientation_and_stability(ys: np.ndarray, xs: np.ndarray) -> tuple[float, float]:
    if xs.size < 6:
        return 0.0, 0.0
    pts = np.column_stack((xs.astype(np.float64), ys.astype(np.float64)))
    pts -= pts.mean(axis=0)
    cov = np.cov(pts, rowvar=False)
    eigvals, eigvecs = np.linalg.eigh(cov)
    eigvals = np.maximum(eigvals, 1e-9)
    major_vec = eigvecs[:, 1]
    angle_deg = float(np.degrees(np.arctan2(major_vec[1], major_vec[0]))) % 180.0
    stability = float(eigvals[1] / eigvals[0])
    return angle_deg, stability


def _angle_diff_deg(a: float, b: float) -> float:
    return float(abs(((a - b + 90.0) % 180.0) - 90.0))


def _compute_hog_signature(bgr_roi: np.ndarray, core_roi: np.ndarray, bins: int = 8) -> np.ndarray:
    gray = cv2.cvtColor(bgr_roi, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.hypot(gx, gy)
    ang = (np.degrees(np.arctan2(gy, gx)) + 180.0) % 180.0
    valid = (core_roi > 0) & (mag > 12.0)
    if not np.any(valid):
        return np.zeros(bins, dtype=np.float32)
    hist, _ = np.histogram(ang[valid], bins=bins, range=(0.0, 180.0), weights=mag[valid])
    hist = hist.astype(np.float32)
    norm = float(np.linalg.norm(hist))
    return (hist / norm) if norm > 1e-6 else np.zeros(bins, dtype=np.float32)


def _compute_axis_profiles(fg_roi: np.ndarray, pocket_roi: np.ndarray, bins: int = 16) -> tuple[np.ndarray, np.ndarray]:
    sub_fg = (fg_roi > 0).astype(np.float32)
    sub_pm = (pocket_roi > 0).astype(np.float32)
    px = np.sum(sub_fg, axis=0) / np.maximum(1.0, np.sum(sub_pm, axis=0))
    py = np.sum(sub_fg, axis=1) / np.maximum(1.0, np.sum(sub_pm, axis=1))
    px_bin = cv2.resize(px.reshape(1, -1), (bins, 1), interpolation=cv2.INTER_AREA).ravel().astype(np.float32)
    py_bin = cv2.resize(py.reshape(-1, 1), (1, bins), interpolation=cv2.INTER_AREA).ravel().astype(np.float32)
    return px_bin, py_bin


def _measure_pocket_foreground(
    fg_raw: np.ndarray,
    fg_clean: np.ndarray,
    cache: PocketMaskCache,
    px_per_mm: float,
) -> tuple[float, float, int, float, float, float, float, float]:
    x, y, rw, rh = cache.roi_xywh
    raw_c = fg_raw[y:y + rh, x:x + rw]
    clean_c = fg_clean[y:y + rh, x:x + rw]
    core_bool = cache.core_roi > 0
    ring_bool = cache.ring_roi > 0

    raw_in_core = (raw_c > 0) & core_bool
    core_coverage = float(np.count_nonzero(raw_in_core) / max(1, int(np.count_nonzero(core_bool))))

    ring_fg = (clean_c > 0) & ring_bool
    ring_coverage = float(np.count_nonzero(ring_fg) / max(1, int(np.count_nonzero(ring_bool))))

    num_cc, _, stats, _ = cv2.connectedComponentsWithStats(raw_in_core.astype(np.uint8))
    largest_cc_px = int(stats[1:, cv2.CC_STAT_AREA].max()) if num_cc > 1 else 0

    tool_fg = (clean_c > 0) & ((cache.pocket_roi > 0) | ring_bool)
    ys, xs = np.nonzero(tool_fg)
    if xs.size >= 5:
        pts = np.column_stack((xs, ys)).astype(np.float32)
        (_, _), (mrw, mrh), _ = cv2.minAreaRect(pts)
        length_mm = float(max(mrw, mrh) / max(1e-6, px_per_mm))
        width_mm = float(min(mrw, mrh) / max(1e-6, px_per_mm))
        angle_deg, axis_stability = _pca_orientation_and_stability(ys, xs)
    else:
        length_mm = width_mm = angle_deg = axis_stability = 0.0

    outside_max_dist_mm = float(cache.outside_dist_mm_roi[ring_fg].max()) if np.any(ring_fg) else 0.0
    return (
        core_coverage, ring_coverage, largest_cc_px,
        length_mm, width_mm, angle_deg, axis_stability, outside_max_dist_mm,
    )


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na < 1e-6 or nb < 1e-6:
        return 1.0
    return float(np.dot(a, b) / (na * nb))


def _fiducial_exclusion_mask(shape_hw: tuple[int, int], spec: FiducialSpec | None) -> np.ndarray:
    mask = np.zeros(shape_hw, dtype=np.uint8)
    if spec is None:
        return mask
    h, w = shape_hw
    pad_x = max(24, int(round((spec.tag_margin_mm * 2.2 / spec.tray_width_mm) * w)))
    pad_y = max(24, int(round((spec.tag_margin_mm * 2.2 / spec.tray_height_mm) * h)))
    for (x0, x1), (y0, y1) in (
        ((0, pad_x), (0, pad_y)),
        ((w - pad_x, w), (0, pad_y)),
        ((w - pad_x, w), (h - pad_y, h)),
        ((0, pad_x), (h - pad_y, h)),
    ):
        mask[max(0, y0):min(h, y1), max(0, x0):min(w, x1)] = 255
    return mask


def _foreground_with_shadow_filter(
    base_bgr: np.ndarray,
    curr_bgr: np.ndarray,
    base_lab: np.ndarray,
    corrected_lab: np.ndarray,
    delta_lab: np.ndarray,
    noise_threshold: np.ndarray,
    base_grad: np.ndarray,
    curr_grad: np.ndarray | None,
    cfg: dict,
) -> np.ndarray:
    changed = delta_lab > noise_threshold
    if cfg.get("shadow_rejection_enabled", True) and np.any(changed):
        ys, xs = np.nonzero(changed)
        grad_now = compute_grad_magnitude(curr_bgr) if curr_grad is None else curr_grad
        b_lab_c = base_lab[ys, xs]
        c_lab_c = corrected_lab[ys, xs]
        l_drop = b_lab_c[:, 0] - c_lab_c[:, 0]
        chroma_delta = np.hypot(b_lab_c[:, 1] - c_lab_c[:, 1], b_lab_c[:, 2] - c_lab_c[:, 2])
        soft_shadow = (
            (l_drop >= cfg["shadow_min_l_drop"])
            & (chroma_delta <= cfg["shadow_max_chroma_delta"])
            & (grad_now[ys, xs] <= base_grad[ys, xs] + cfg["shadow_max_grad_increase"])
        )
        # Physical Lambertian shadow invariance on colored pocket floors, computed only on changed pixels.
        base_chroma = np.hypot(b_lab_c[:, 1] - 128.0, b_lab_c[:, 2] - 128.0)
        ratio = (curr_bgr[ys, xs].astype(np.float32) + 8.0) / (base_bgr[ys, xs].astype(np.float32) + 8.0)
        mean_r = np.mean(ratio, axis=1)
        std_r = np.std(ratio, axis=1)
        lambert_shadow = (
            (base_chroma >= 12.0)
            & (l_drop >= cfg["shadow_min_l_drop"])
            & (mean_r >= 0.35)
            & (mean_r <= 0.95)
            & (std_r <= 0.045)
        )
        changed[ys, xs] = ~(soft_shadow | lambert_shadow)
    return np.where(changed, 255, 0).astype(np.uint8)


def build_tray_profile_v2(
    tray_id: str,
    empty_frames_rect: Sequence[np.ndarray],
    occupied_frames_rect: Sequence[np.ndarray],
    pockets: Sequence[PocketSpec],
    px_per_mm: float,
    storage_mode: StorageMode = StorageMode.SLOT_TRAY,
    fiducial_spec: FiducialSpec | None = None,
    camera_calibration: CameraCalibration | None = None,
    policy: dict | None = None,
    build_material_refs: bool = True,
    material_verifier=None,
) -> TrayProfileV2:
    """Build a multi-frame calibrated V2 tray profile with cached ROI masks & material refs."""
    cfg = {**DEFAULT_POCKET_POLICY, **(policy or {})}
    if not empty_frames_rect or not occupied_frames_rect:
        raise ValueError("At least one empty frame and one occupied frame are required.")
    if not pockets or px_per_mm <= 0:
        raise ValueError("At least one pocket and positive px_per_mm are required.")
    shape = empty_frames_rect[0].shape
    h, w = shape[:2]
    for frame in (*empty_frames_rect, *occupied_frames_rect):
        if frame.shape != shape or frame.dtype != np.uint8:
            raise ValueError("All calibration frames must share the same uint8 BGR shape.")

    pocket_map: dict[str, PocketSpec] = {}
    mask_caches: dict[str, PocketMaskCache] = {}
    union_with_rings = np.zeros((h, w), dtype=np.uint8)
    for spec in pockets:
        if spec.pocket_id in pocket_map:
            raise ValueError(f"Duplicate pocket_id '{spec.pocket_id}'.")
        cache = build_pocket_mask_cache(
            spec.pocket_id, (h, w), spec.polygon_px,
            cfg["core_erode_px"], cfg["ring_dilate_px"], px_per_mm,
        )
        pocket_map[spec.pocket_id] = spec
        mask_caches[spec.pocket_id] = cache
        x, y, rw, rh = cache.roi_xywh
        sub_union = cv2.bitwise_or(cache.pocket_roi, cache.ring_roi)
        union_with_rings[y:y + rh, x:x + rw] = cv2.bitwise_or(union_with_rings[y:y + rh, x:x + rw], sub_union)

    stable_bg_mask = cv2.bitwise_not(union_with_rings)
    stable_bg_mask = cv2.bitwise_and(stable_bg_mask, cv2.bitwise_not(_fiducial_exclusion_mask((h, w), fiducial_spec)))
    stable_bg_mask[:4, :] = 0
    stable_bg_mask[-4:, :] = 0
    stable_bg_mask[:, :4] = 0
    stable_bg_mask[:, -4:] = 0
    stable_bool = stable_bg_mask > 0

    baseline_bgr = np.median(np.stack(empty_frames_rect, axis=0), axis=0).astype(np.uint8)
    base_lab = to_lab_f32(baseline_bgr)
    base_grad = compute_grad_magnitude(baseline_bgr)
    empty_deltas = []
    for frame in empty_frames_rect:
        corr, _ = compensate_illumination_lab(base_lab, to_lab_f32(frame), stable_bool, cfg)
        empty_deltas.append(np.linalg.norm(base_lab - corr, axis=2))
    delta_stack = np.stack(empty_deltas, axis=0)
    med = np.median(delta_stack, axis=0)
    mad = np.median(np.abs(delta_stack - med), axis=0)
    noise_threshold = np.maximum(
        cfg["lab_threshold_floor"], med + cfg["noise_multiplier"] * 1.4826 * mad,
    ).astype(np.float32)

    open_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    occ_fgs = []
    for frame in occupied_frames_rect:
        corr, _ = compensate_illumination_lab(base_lab, to_lab_f32(frame), stable_bool, cfg)
        delta = np.linalg.norm(base_lab - corr, axis=2)
        fg_raw = _foreground_with_shadow_filter(
            baseline_bgr, frame, base_lab, corr, delta, noise_threshold, base_grad, compute_grad_magnitude(frame), cfg,
        )
        fg_clean = cv2.morphologyEx(fg_raw, cv2.MORPH_OPEN, open_k)
        occ_fgs.append((frame, fg_raw, fg_clean))

    verifier = None
    if build_material_refs:
        from .material_verifier import MaterialVerifierV2
        verifier = material_verifier or MaterialVerifierV2()

    calibrations: dict[str, PocketCalibration] = {}
    material_refs = {}
    for pid, cache in mask_caches.items():
        empty_covs, empty_ccs = [], []
        for delta in empty_deltas:
            fg_raw = np.where(delta > noise_threshold, 255, 0).astype(np.uint8)
            fg_clean = cv2.morphologyEx(fg_raw, cv2.MORPH_OPEN, open_k)
            ecov, _, ecc, *_ = _measure_pocket_foreground(fg_raw, fg_clean, cache, px_per_mm)
            empty_covs.append(ecov)
            empty_ccs.append(ecc)

        x, y, rw, rh = cache.roi_xywh
        occ_covs, occ_lens, occ_wids, occ_angs, occ_stabs = [], [], [], [], []
        hogs, prof_xs, prof_ys = [], [], []
        for frame, fg_raw, fg_clean in occ_fgs:
            cov, _, _, length_mm, width_mm, ang, stab, _ = _measure_pocket_foreground(
                fg_raw, fg_clean, cache, px_per_mm,
            )
            occ_covs.append(cov)
            occ_lens.append(length_mm)
            occ_wids.append(width_mm)
            occ_angs.append(ang)
            occ_stabs.append(stab)
            hogs.append(_compute_hog_signature(frame[y:y + rh, x:x + rw], cache.core_roi))
            px_b, py_b = _compute_axis_profiles(fg_clean[y:y + rh, x:x + rw], cache.pocket_roi)
            prof_xs.append(px_b)
            prof_ys.append(py_b)

        mean_hog = np.mean(np.stack(hogs, axis=0), axis=0)
        hog_norm = float(np.linalg.norm(mean_hog))
        if hog_norm > 1e-6:
            mean_hog = mean_hog / hog_norm
        calibrations[pid] = PocketCalibration(
            pocket_id=pid,
            empty_noise_coverage_p99=float(np.percentile(empty_covs, 99)),
            empty_largest_cc_p99=float(np.percentile(empty_ccs, 99)),
            occupied_coverage_mean=float(np.mean(occ_covs)),
            occupied_coverage_min=float(np.min(occ_covs)),
            occupied_coverage_max=float(np.max(occ_covs)),
            occupied_length_mm=float(np.median(occ_lens)),
            occupied_width_mm=float(np.median(occ_wids)),
            occupied_angle_deg=float(np.median(occ_angs)),
            occupied_axis_stability=float(np.median(occ_stabs)),
            occupied_hog_signature=tuple(float(v) for v in mean_hog),
            occupied_profile_x=tuple(float(v) for v in np.mean(np.stack(prof_xs, axis=0), axis=0)),
            occupied_profile_y=tuple(float(v) for v in np.mean(np.stack(prof_ys, axis=0), axis=0)),
            empty_frame_count=len(empty_frames_rect),
            occupied_frame_count=len(occupied_frames_rect),
        )
        if verifier is not None:
            material_refs[pid] = verifier.build_reference(pid, occupied_frames_rect, cache)

    status = "CALIBRATED" if (len(empty_frames_rect) >= 10 and len(occupied_frames_rect) >= 5) else "EXPERIMENTAL_LOW_SAMPLE"
    return TrayProfileV2(
        tray_id=tray_id,
        storage_mode=storage_mode,
        rectified_size_wh=(w, h),
        px_per_mm=px_per_mm,
        baseline_bgr=baseline_bgr,
        noise_threshold_lab=noise_threshold,
        stable_bg_mask=stable_bg_mask,
        pockets=pocket_map,
        calibrations=calibrations,
        fiducial_spec=fiducial_spec,
        camera_calibration=camera_calibration,
        calibration_status=status,
        baseline_lab_f32=base_lab,
        baseline_grad_f32=base_grad,
        mask_caches=mask_caches,
        material_references=material_refs,
    )


def _scan_fod(
    fg_clean: np.ndarray,
    stable_bg_mask: np.ndarray,
    px_per_mm: float,
    policy: dict,
) -> tuple[FodDetection, ...]:
    fod_mask = cv2.bitwise_and(fg_clean, stable_bg_mask)
    min_area = max(float(policy["min_fod_area_px"]), float(policy["min_fod_area_mm2"]) * (px_per_mm ** 2))
    num_cc, _, stats, centroids = cv2.connectedComponentsWithStats(fod_mask)
    detections: list[FodDetection] = []
    for idx in range(1, num_cc):
        area_px = int(stats[idx, cv2.CC_STAT_AREA])
        if area_px >= min_area:
            bx, by, bw, bh = (int(stats[idx, k]) for k in (
                cv2.CC_STAT_LEFT, cv2.CC_STAT_TOP, cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT,
            ))
            cx, cy = float(centroids[idx, 0]), float(centroids[idx, 1])
            detections.append(FodDetection((bx, by, bw, bh), area_px, float(area_px / (px_per_mm ** 2)), (cx, cy)))
    return tuple(detections)


def inspect_tray_v2(
    profile: TrayProfileV2,
    rectified_bgr: np.ndarray,
    localization_method: str = "EXPLICIT_CORNERS",
    policy: dict | None = None,
    evaluate_pockets: set[str] | None = None,
    precomputed_lab: np.ndarray | None = None,
) -> TrayInspectionV2:
    """Evaluate every pocket independently inside cached core/ring ROIs plus shadow & FOD gates."""
    t_total = perf_counter()
    cfg = {**DEFAULT_POCKET_POLICY, **(policy or {})}
    stage_ms: dict[str, float] = {}
    h, w = rectified_bgr.shape[:2]
    if (w, h) != profile.rectified_size_wh:
        raise ValueError(f"Frame size {(w, h)} does not match profile {profile.rectified_size_wh}.")

    t0 = perf_counter()
    base_lab = profile.baseline_lab_f32 if profile.baseline_lab_f32 is not None else to_lab_f32(profile.baseline_bgr)
    base_grad = profile.baseline_grad_f32 if profile.baseline_grad_f32 is not None else compute_grad_magnitude(profile.baseline_bgr)
    curr_lab = precomputed_lab if precomputed_lab is not None else to_lab_f32(rectified_bgr)
    stable_bool = profile.stable_bg_mask > 0
    corrected_lab, quality_reasons = compensate_illumination_lab(base_lab, curr_lab, stable_bool, cfg)
    delta_lab = np.linalg.norm(base_lab - corrected_lab, axis=2)
    bg_p90 = float(np.percentile(delta_lab[stable_bool], 90)) if np.any(stable_bool) else 999.0
    if bg_p90 > cfg["max_bg_p90_lab"]:
        quality_reasons.append(f"BACKGROUND_DELTA_P90_HIGH:{bg_p90:.1f}")
    stage_ms["illumination_and_delta_ms"] = (perf_counter() - t0) * 1000.0

    if quality_reasons:
        review_map = {
            pid: PocketMeasurement(pid, PocketState.REVIEW_REQUIRED, 0.0, 0.0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, tuple(quality_reasons))
            for pid in profile.pockets
        }
        return TrayInspectionV2(
            tray_id=profile.tray_id, localization_method=localization_method,
            quality_ok=False, quality_reasons=tuple(quality_reasons),
            pockets=review_map, fod_detections=(), occupied_pocket_ids=(), vacant_pocket_ids=(),
            elapsed_ms=(perf_counter() - t_total) * 1000.0, stage_ms=stage_ms,
            calibration_status=profile.calibration_status,
        )

    t1 = perf_counter()
    fg_raw = _foreground_with_shadow_filter(
        profile.baseline_bgr, rectified_bgr, base_lab, corrected_lab, delta_lab,
        profile.noise_threshold_lab, base_grad, None, cfg,
    )
    open_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    fg_clean = cv2.morphologyEx(fg_raw, cv2.MORPH_OPEN, open_k)
    measurements: dict[str, PocketMeasurement] = {}
    occupied_ids: list[str] = []
    vacant_ids: list[str] = []

    for pid, spec in profile.pockets.items():
        if evaluate_pockets is not None and pid not in evaluate_pockets:
            measurements[pid] = PocketMeasurement(
                pid, PocketState.REVIEW_REQUIRED, 0.0, 0.0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, ("NOT_EVALUATED",),
            )
            continue
        cache = profile.mask_caches.get(pid) or build_pocket_mask_cache(
            pid, (h, w), spec.polygon_px, cfg["core_erode_px"], cfg["ring_dilate_px"], profile.px_per_mm,
        )
        core_cov, ring_cov, largest_cc, length_mm, width_mm, ang, stab, outside_mm = _measure_pocket_foreground(
            fg_raw, fg_clean, cache, profile.px_per_mm,
        )
        cal = profile.calibrations[pid]
        empty_cov_max = max(cfg["empty_coverage_floor"], cal.empty_noise_coverage_p99 * 1.5 + 0.005)
        empty_cc_max = max(cfg["empty_cc_floor_px"], cal.empty_largest_cc_p99 * 1.5)
        occ_cov_min = max(empty_cov_max * 2.0, cfg["occupied_coverage_floor"], cal.occupied_coverage_min * 0.55)

        if core_cov <= empty_cov_max and largest_cc <= empty_cc_max and outside_mm <= cfg["max_outside_mm"]:
            state = PocketState.VACANT
            reasons: tuple[str, ...] = ()
            hog_sim = 0.0
            prof_l1 = 1.0
            ang_delta = 0.0
            vacant_ids.append(pid)
        elif core_cov < occ_cov_min:
            state = PocketState.REVIEW_REQUIRED
            reasons = ("COVERAGE_IN_HYSTERESIS_BAND",)
            hog_sim = 0.0
            prof_l1 = 1.0
            ang_delta = 0.0
        else:
            x, y, rw, rh = cache.roi_xywh
            hog_now = _compute_hog_signature(rectified_bgr[y:y + rh, x:x + rw], cache.core_roi)
            hog_ref = np.asarray(cal.occupied_hog_signature, dtype=np.float32)
            hog_sim = _cosine_similarity(hog_now, hog_ref)
            px_now, py_now = _compute_axis_profiles(fg_clean[y:y + rh, x:x + rw], cache.pocket_roi)
            prof_l1 = float(0.5 * (
                np.mean(np.abs(px_now - np.asarray(cal.occupied_profile_x, dtype=np.float32)))
                + np.mean(np.abs(py_now - np.asarray(cal.occupied_profile_y, dtype=np.float32)))
            ))
            ang_delta = _angle_diff_deg(ang, cal.occupied_angle_deg)
            stable_axis = min(stab, cal.occupied_axis_stability) >= cfg["min_axis_stability"]

            hazard_reasons = []
            mismatch_reasons = []
            if ring_cov > cfg["max_ring_spillover"] or (
                outside_mm > cfg["max_outside_mm"] and ring_cov >= cfg["min_spillover_ring_coverage"]
            ):
                hazard_reasons.append("RING_SPILLOVER_HAZARD")
            if stable_axis and ang_delta > cfg["max_angle_delta_deg"]:
                hazard_reasons.append("ANGLE_MISALIGNED_HAZARD")
            if cal.occupied_length_mm > 1e-3 and abs(length_mm - cal.occupied_length_mm) / cal.occupied_length_mm > cfg["length_tolerance_ratio"]:
                mismatch_reasons.append("LENGTH_MISMATCH")
            if cal.occupied_width_mm > 1e-3 and abs(width_mm - cal.occupied_width_mm) / cal.occupied_width_mm > cfg["width_tolerance_ratio"]:
                mismatch_reasons.append("WIDTH_MISMATCH")
            if hog_sim < cfg["min_hog_cosine_sim"] and prof_l1 > cfg["max_profile_l1_dist"]:
                mismatch_reasons.append("DESCRIPTOR_MISMATCH")

            if hazard_reasons:
                state = PocketState.MISALIGNED_HAZARD
                reasons = tuple(hazard_reasons + mismatch_reasons)
            elif mismatch_reasons:
                state = PocketState.WRONG_TOOL_OR_SIZE
                reasons = tuple(mismatch_reasons)
            else:
                state = PocketState.OCCUPIED
                reasons = ()
                occupied_ids.append(pid)

        measurements[pid] = PocketMeasurement(
            pocket_id=pid, state=state, core_coverage=core_cov, ring_coverage=ring_cov,
            largest_cc_area_px=largest_cc, length_mm=length_mm, width_mm=width_mm,
            angle_deg=ang, angle_delta_deg=ang_delta, hog_cosine_sim=hog_sim,
            profile_l1_dist=prof_l1, outside_max_dist_mm=outside_mm, reasons=reasons,
        )
    stage_ms["per_pocket_eval_ms"] = (perf_counter() - t1) * 1000.0

    t2 = perf_counter()
    fods = _scan_fod(fg_clean, profile.stable_bg_mask, profile.px_per_mm, cfg)
    stage_ms["fod_scan_ms"] = (perf_counter() - t2) * 1000.0

    return TrayInspectionV2(
        tray_id=profile.tray_id, localization_method=localization_method,
        quality_ok=True, quality_reasons=(), pockets=measurements,
        fod_detections=fods, occupied_pocket_ids=tuple(occupied_ids),
        vacant_pocket_ids=tuple(vacant_ids), elapsed_ms=(perf_counter() - t_total) * 1000.0,
        stage_ms=stage_ms, calibration_status=profile.calibration_status,
    )
