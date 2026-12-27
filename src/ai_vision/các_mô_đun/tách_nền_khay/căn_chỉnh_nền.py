"""Căn chỉnh tinh hai ảnh khay đã được nắn thẳng."""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class KếtQuảCănChỉnhNền:
    ảnh_đã_căn_chỉnh: np.ndarray
    ma_trận_warp: np.ndarray
    tương_quan_ecc: float
    mask_hợp_lệ: np.ndarray
    phương_pháp: str = "ECC_EUCLIDEAN"
    chẩn_đoán: dict | None = None


class BộCănChỉnhNền:
    def __init__(self, method: str = "ECC_EUCLIDEAN", adaptive_options: dict | None = None,
                 quality_policy: dict | None = None, minimum_region_correlation: float = .8):
        if method not in ("ECC_EUCLIDEAN", "PHASE_TRANSLATION_EXPERIMENTAL", "ECC_PYRAMID_EXPERIMENTAL", "ECC_EUCLIDEAN_ADAPTIVE"):
            raise ValueError("Unsupported alignment method.")
        self.method = method
        self.adaptive_options, self.quality_policy = adaptive_options, quality_policy
        self.minimum_region_correlation = minimum_region_correlation

    def căn_chỉnh(
        self,
        baseline_bgr: np.ndarray,
        inspection_bgr: np.ndarray,
        mask_nền_ổn_định: np.ndarray | None = None,
        baseline_gray: np.ndarray | None = None,
    ) -> KếtQuảCănChỉnhNền:
        if not self._valid(baseline_bgr, inspection_bgr):
            raise ValueError("Baseline and inspection must be same-sized uint8 BGR images.")
        if mask_nền_ổn_định is not None:
            if (
                not isinstance(mask_nền_ổn_định, np.ndarray)
                or mask_nền_ổn_định.shape != baseline_bgr.shape[:2]
                or mask_nền_ổn_định.dtype != np.uint8
                or not np.any(mask_nền_ổn_định)
            ):
                raise ValueError("Stable-background mask must be a non-empty uint8 image matching the frame.")
        height, width = baseline_bgr.shape[:2]
        warp = np.eye(2, 3, dtype=np.float32)
        if baseline_gray is None:
            baseline_gray = cv2.cvtColor(baseline_bgr, cv2.COLOR_BGR2GRAY)
        elif baseline_gray.dtype != np.uint8 or baseline_gray.shape != (height, width):
            raise ValueError("Cached grayscale geometry mismatch.")
        inspection_gray = cv2.cvtColor(inspection_bgr, cv2.COLOR_BGR2GRAY)
        diagnostic = None
        try:
            # A tighter epsilon repeatedly exhausted all 100 iterations on
            # nearly stationary textured trays despite a stable transform.
            if self.method == "ECC_EUCLIDEAN":
                correlation, warp = cv2.findTransformECC(
                    baseline_gray, inspection_gray, warp, cv2.MOTION_EUCLIDEAN,
                    (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-5),
                    inputMask=mask_nền_ổn_định,
                )
            elif self.method == "ECC_EUCLIDEAN_ADAPTIVE":
                from .căn_chỉnh_thích_nghi import ecc_thích_nghi
                correlation, warp, diagnostic = ecc_thích_nghi(baseline_gray, inspection_gray,
                    mask_nền_ổn_định, self.adaptive_options, self.quality_policy, self.minimum_region_correlation)
            elif self.method == "ECC_PYRAMID_EXPERIMENTAL":
                from .căn_chỉnh_đa_tỷ_lệ import ecc_đa_tỷ_lệ
                correlation, warp = ecc_đa_tỷ_lệ(baseline_gray, inspection_gray, mask_nền_ổn_định)
            else:
                window = cv2.createHanningWindow((width, height), cv2.CV_32F)
                if mask_nền_ổn_định is not None:
                    window *= mask_nền_ổn_định > 0
                shift, response = cv2.phaseCorrelate(baseline_gray.astype(np.float32),
                                                    inspection_gray.astype(np.float32), window)
                if not np.isfinite(shift).all() or response < 0.1:
                    raise ValueError("Phase correlation has insufficient support.")
                warp[:, 2] = shift
                correlation = 0.0  # Recompute spatial ECC below; response is not ECC.
        except cv2.error as error:
            raise ValueError("Could not align inspection to baseline.") from error
        aligned = cv2.warpAffine(inspection_bgr, warp, (width, height), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
        support = cv2.warpAffine(np.ones((height, width), dtype=np.float32), warp, (width, height),
                                 flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
        valid = np.where(support >= 0.999, 255, 0).astype(np.uint8)
        if self.method == "PHASE_TRANSLATION_EXPERIMENTAL":
            stable = valid if mask_nền_ổn_định is None else cv2.bitwise_and(valid, mask_nền_ổn_định)
            correlation = cv2.computeECC(baseline_gray, cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY), stable)
        return KếtQuảCănChỉnhNền(aligned, warp, round(float(correlation), 6), valid, self.method, diagnostic)

    @staticmethod
    def _valid(baseline: np.ndarray, inspection: np.ndarray) -> bool:
        return (
            isinstance(baseline, np.ndarray) and isinstance(inspection, np.ndarray)
            and baseline.dtype == np.uint8 and inspection.dtype == np.uint8
            and baseline.ndim == 3 and baseline.shape[2] == 3 and baseline.shape == inspection.shape
        )
