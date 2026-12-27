"""Held-out full-resolution background evidence, separate from ECC's objective."""

import cv2
import numpy as np


def chia_nền_kiểm_chứng(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Spatially distributed tiles; no image-specific corners or coordinates."""
    height, width = mask.shape
    tile = max(16, min(height, width) // 20)
    rows = ((np.arange(height) // tile) % 5).astype(np.uint8)[:, None]
    columns = ((np.arange(width) // tile) % 5).astype(np.uint8)[None, :]
    held = (mask > 0) & ((rows + 2 * columns) % 5 == 0)
    # The outer interpolation footprint is not reliable verification evidence:
    # subpixel motion may lose one border row even with a correct transform.
    # Pocket-validity checks still use the full original warp support downstream.
    held[[0, -1], :] = False
    held[:, [0, -1]] = False
    fit = mask.copy()
    fit[held] = 0
    return fit, held


def _ncc(base: np.ndarray, current: np.ndarray, selected: np.ndarray,
         minimum_pixels: int, minimum_std: float) -> dict:
    count = int(np.count_nonzero(selected))
    if count < minimum_pixels:
        return {"pixels": count, "correlation": None, "reason": "INSUFFICIENT_SUPPORT"}
    a, b = base[selected].astype(np.float64), current[selected].astype(np.float64)
    a -= np.mean(a)
    b -= np.mean(b)
    na, nb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    if min(na, nb) / np.sqrt(count) < minimum_std:
        return {"pixels": count, "correlation": None, "reason": "INSUFFICIENT_TEXTURE"}
    return {"pixels": count, "correlation": float(np.clip(np.dot(a, b) / (na * nb), -1, 1)),
            "reason": None}


def đánh_giá_warp(base: np.ndarray, current: np.ndarray, held: np.ndarray,
                 warp: np.ndarray, options: dict, minimum_correlation: float,
                 minimum_region_correlation: float) -> dict:
    height, width = base.shape
    if not np.isfinite(warp).all():
        return {"accepted": False, "correlation": None, "reasons": ["NONFINITE_WARP"], "regions": []}
    aligned = cv2.warpAffine(current, warp, (width, height),
                            flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    # Match the existing full-resolution pocket-validity footprint exactly.
    support = cv2.warpAffine(np.ones(base.shape, np.float32), warp, (width, height),
                            flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP) >= .999
    selected = held & support
    valid_fraction = float(np.count_nonzero(selected) / max(1, np.count_nonzero(held)))
    global_score = _ncc(base, aligned, selected, options["minimum_support_pixels"], options["minimum_gray_std"])
    regions = []
    for row in range(2):
        for column in range(2):
            window = (slice(row * height // 2, (row + 1) * height // 2),
                      slice(column * width // 2, (column + 1) * width // 2))
            regions.append({"quadrant": [row, column],
                **_ncc(base[window], aligned[window], selected[window],
                       options["minimum_support_pixels"], options["minimum_gray_std"])})
    supported = [region for region in regions if region["correlation"] is not None]
    reasons = []
    if global_score["correlation"] is None or global_score["correlation"] < minimum_correlation:
        reasons.append("LOW_HELD_OUT_CORRELATION")
    if len(supported) < options["minimum_supported_regions"]:
        reasons.append("INSUFFICIENT_HELD_OUT_REGIONS")
    if any(region["correlation"] < minimum_region_correlation for region in supported):
        reasons.append("REGIONAL_ALIGNMENT_DISAGREEMENT")
    if valid_fraction < options["minimum_valid_support_fraction"]:
        reasons.append("HELD_OUT_SUPPORT_LOST")
    ys, xs = np.nonzero(selected)
    spread = [float(np.ptp(xs) / width), float(np.ptp(ys) / height)] if len(xs) else [0., 0.]
    if min(spread) < options["minimum_support_spread_fraction"]:
        reasons.append("HELD_OUT_SUPPORT_NOT_DISTRIBUTED")
    return {"accepted": not reasons, "correlation": global_score["correlation"],
            "valid_support_fraction": valid_fraction, "support_spread_xy": spread,
            "regions": regions, "reasons": reasons}


def khoảng_cách_warp(first: np.ndarray, second: np.ndarray, shape: tuple) -> float:
    height, width = shape
    points = np.float32([[[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]]])
    return float(np.max(np.linalg.norm(cv2.transform(points, first) - cv2.transform(points, second), axis=2)))
