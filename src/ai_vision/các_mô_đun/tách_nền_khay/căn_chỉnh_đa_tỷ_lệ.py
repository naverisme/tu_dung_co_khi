"""Experimental coarse initializer; always refine using full-resolution ECC."""

import cv2
import numpy as np


def ecc_đa_tỷ_lệ(baseline_gray: np.ndarray, current_gray: np.ndarray,
                 stable_mask: np.ndarray | None) -> tuple[float, np.ndarray]:
    base, current, mask = baseline_gray, current_gray, stable_mask
    levels = 0
    while max(base.shape) > 640 and min(base.shape) >= 128:
        base, current = cv2.pyrDown(base), cv2.pyrDown(current)
        if mask is not None:
            # Exclude mixed object/background pixels before decimation. The
            # full-resolution refinement still uses the original stable mask.
            mask = cv2.erode(mask, np.ones((5, 5), np.uint8))[::2, ::2].copy()
        levels += 1
    identity = np.eye(2, 3, dtype=np.float32)
    warp = identity.copy()
    if levels and (mask is None or np.any(mask)):
        try:
            _, warp = cv2.findTransformECC(base, current, warp, cv2.MOTION_EUCLIDEAN,
                (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 50, 1e-4), inputMask=mask)
            # pyrDown samples exactly on the factor-two coordinate grid, even
            # for odd dimensions; rotation is unchanged, translation rescales.
            warp[:, 2] *= 2 ** levels
            if not np.isfinite(warp).all():
                warp = identity.copy()
        except cv2.error:
            warp = identity.copy()
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-5)
    try:
        return cv2.findTransformECC(baseline_gray, current_gray, warp, cv2.MOTION_EUCLIDEAN,
                                    criteria, inputMask=stable_mask)
    except cv2.error:
        # A poor coarse estimate must not remove the previous identity-start
        # path. If that also fails, the caller reports alignment failure.
        if np.array_equal(warp, identity):
            raise
        return cv2.findTransformECC(baseline_gray, current_gray, identity, cv2.MOTION_EUCLIDEAN,
                                    criteria, inputMask=stable_mask)
