"""Measure local residual translation on visible background; never warp the tool."""

import cv2
import numpy as np


def đo_căn_chỉnh_cục_bộ(base: np.ndarray, current: np.ndarray, ring: np.ndarray,
                        pocket: np.ndarray, policy: dict,
                        blurred_grays: tuple[np.ndarray, np.ndarray] | None = None) -> dict:
    if np.count_nonzero(ring) < policy["minimum_ring_pixels"]:
        return {"reasons": ["INSUFFICIENT_LOCAL_ALIGNMENT_SUPPORT"]}
    if blurred_grays is None:
        first = cv2.GaussianBlur(cv2.cvtColor(base, cv2.COLOR_BGR2GRAY), (5, 5), 0).astype(np.float32)
        second = cv2.GaussianBlur(cv2.cvtColor(current, cv2.COLOR_BGR2GRAY), (5, 5), 0).astype(np.float32)
    else:
        first, second = blurred_grays
    x, y, pw, ph = cv2.boundingRect(pocket)
    bound = max(1, int(np.ceil(min(pw, ph) * policy["maximum_local_translation_fraction"]))) + 1
    ys, xs = np.nonzero(ring)
    safe = (ys >= bound) & (xs >= bound) & (ys < first.shape[0] - bound) & (xs < first.shape[1] - bound)
    ys, xs = ys[safe], xs[safe]
    patches, supported = [], []
    # Independent quadrants prevent one changed surface patch from dragging a free optimizer.
    for left in (True, False):
        for top in (True, False):
            selected = ((xs < x + pw / 2) == left) & ((ys < y + ph / 2) == top)
            yy, xx = ys[selected], xs[selected]
            if len(xx) < policy["minimum_ring_pixels"]:
                continue
            step = max(1, len(xx) // 1500)
            yy, xx = yy[::step], xx[::step]
            values = first[yy, xx].astype(np.float32, copy=False)
            values = values - values.mean()
            norm = np.linalg.norm(values)
            if norm < 1e-6:
                continue
            best = (-1.0, 0, 0)

            def score_shift(dx: int, dy: int) -> None:
                nonlocal best
                target = second[yy + dy, xx + dx].astype(np.float32, copy=False)
                target = target - target.mean()
                score = float(np.dot(values, target) / max(norm * np.linalg.norm(target), 1e-9))
                if score > best[0]:
                    best = (score, dx, dy)

            stride = 3 if bound >= 5 else 1
            coarse = sorted(set(range(-bound, bound + 1, stride)) | {-bound, 0, bound})
            for dy in coarse:
                for dx in coarse:
                    score_shift(dx, dy)
            if stride > 1:
                _, coarse_dx, coarse_dy = best
                for dy in range(max(-bound, coarse_dy - stride + 1), min(bound, coarse_dy + stride - 1) + 1):
                    for dx in range(max(-bound, coarse_dx - stride + 1), min(bound, coarse_dx + stride - 1) + 1):
                        score_shift(dx, dy)
            score, dx, dy = best
            fraction = float(np.hypot(dx, dy) / min(pw, ph))
            good = score >= policy["minimum_local_ncc"] and fraction <= policy["maximum_local_translation_fraction"]
            record = {"quadrant": [left, top], "ncc": score, "dx": dx, "dy": dy,
                      "translation_fraction": fraction, "supported": bool(good)}
            patches.append(record)
            if good:
                supported.append(record)
    reasons = [] if len(supported) >= policy["minimum_local_supported_patches"] else ["LOCAL_ALIGNMENT_UNCERTAIN"]
    return {"method": "BOUNDED_BACKGROUND_QUADRANT_NCC", "patches": patches,
            "supported_patches": len(supported), "reasons": reasons, "transform_applied": False}
