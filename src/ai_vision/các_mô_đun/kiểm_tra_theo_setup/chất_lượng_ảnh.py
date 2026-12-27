"""Quality checks before pocket occupancy or size can receive a verdict."""

from dataclasses import dataclass
from typing import Mapping

import cv2
import numpy as np

from ..tách_nền_khay.căn_chỉnh_nền import KếtQuảCănChỉnhNền
from ..tách_nền_khay.chênh_lệch_cố_định import ChênhLệchCốĐịnh, MẫuNềnCốĐịnh


@dataclass(frozen=True)
class ChấtLượngẢnh:
    đạt: bool
    lý_do: tuple[str, ...]
    số_đo: dict
    cảnh_báo: tuple[str, ...] = ()


def _edge_focus_ratio(base: np.ndarray, current: np.ndarray, stable: np.ndarray) -> tuple[float | None, float]:
    """Compare only reference edges, ignoring texture-free background pixels."""
    base32 = base.astype(np.float32)
    now32 = current.astype(np.float32)
    base_edge = cv2.magnitude(cv2.Sobel(base32, cv2.CV_32F, 1, 0, ksize=3),
                              cv2.Sobel(base32, cv2.CV_32F, 0, 1, ksize=3))
    now_edge = cv2.magnitude(cv2.Sobel(now32, cv2.CV_32F, 1, 0, ksize=3),
                             cv2.Sobel(now32, cv2.CV_32F, 0, 1, ksize=3))
    reference_p75 = float(np.percentile(base_edge[stable], 75))
    selected = stable & (base_edge >= max(6.0, reference_p75))
    if reference_p75 < 6.0 or np.count_nonzero(selected) < 200:
        return None, reference_p75
    denominator = float(np.median(base_edge[selected]))
    ratio = float(np.median(now_edge[selected]) / max(denominator, 1e-6))
    return ratio, reference_p75


def kiểm_tra_chất_lượng(
    nền: MẫuNềnCốĐịnh, căn: KếtQuảCănChỉnhNền, delta: ChênhLệchCốĐịnh,
    masks_hốc: Mapping[str, np.ndarray], chính_sách: dict,
) -> ChấtLượngẢnh:
    valid = căn.mask_hợp_lệ > 0
    stable = (nền.mask_ổn_định > 0) & valid
    if not np.any(stable):
        return ChấtLượngẢnh(False, ("NO_VALID_BACKGROUND",), {})
    gray_base = cv2.cvtColor(nền.ảnh_nền, cv2.COLOR_BGR2GRAY)
    gray_now = cv2.cvtColor(căn.ảnh_đã_căn_chỉnh, cv2.COLOR_BGR2GRAY)
    affine = delta.bù_sáng["method"] == "ROBUST_L_AFFINE_AB_SHIFT"
    if affine:
        # Compare texture after bounded illumination compensation, not raw gain.
        gray_base = cv2.cvtColor(nền.ảnh_nền, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float64)
        gray_now = delta.lab_đã_bù[..., 0].astype(np.float64)
    base_sharp = float(np.var(cv2.Laplacian(gray_base, cv2.CV_64F)[stable]))
    sharp = float(np.var(cv2.Laplacian(gray_now, cv2.CV_64F)[stable]))
    sharp_ratio = sharp / max(base_sharp, 1e-6)
    edge_ratio, reference_edge_p75 = _edge_focus_ratio(gray_base, gray_now, stable)
    p90 = float(np.percentile(delta.delta[stable], 90))
    shift = float(np.max(np.abs(delta.dịch_lab)))
    height, width = valid.shape
    translation = max(abs(float(căn.ma_trận_warp[0, 2])) / width,
                      abs(float(căn.ma_trận_warp[1, 2])) / height)
    rotation = abs(float(np.degrees(np.arctan2(căn.ma_trận_warp[1, 0], căn.ma_trận_warp[0, 0]))))
    invalid = {key: float(np.count_nonzero((mask > 0) & ~valid) / np.count_nonzero(mask))
               for key, mask in masks_hốc.items()}
    reasons = list(delta.bù_sáng["reasons"])
    if căn.phương_pháp == "ECC_EUCLIDEAN_ADAPTIVE" and not (căn.chẩn_đoán or {}).get("verified", False):
        reasons.append("UNVERIFIED_ALIGNMENT")
    warnings = []
    if edge_ratio is None:
        warnings.append("FOCUS_REFERENCE_LOW_TEXTURE")
    blur_confirmed = (edge_ratio is not None
                      and sharp_ratio < chính_sách["minimum_sharpness_ratio"]
                      and edge_ratio < chính_sách.get("minimum_edge_retention_ratio", 0.85))
    if (edge_ratio is not None and not blur_confirmed
            and sharp_ratio < chính_sách["minimum_sharpness_ratio"]
            and edge_ratio < chính_sách.get("focus_warning_edge_retention_ratio", 0.95)):
        warnings.append("FOCUS_POSSIBLY_SOFT")
    checks = [
        (not np.isfinite(căn.tương_quan_ecc) or căn.tương_quan_ecc < chính_sách["minimum_ecc"], "LOW_ALIGNMENT"),
        (p90 > chính_sách["maximum_background_delta_p90"], "BACKGROUND_CHANGED"),
        (base_sharp < 1e-6 or blur_confirmed, "BLUR_OR_NO_TEXTURE"),
        (not affine and shift > chính_sách["maximum_lab_shift"], "LIGHTING_SHIFT"),
        (max(invalid.values()) > chính_sách["maximum_invalid_pocket_fraction"], "INVALID_WARP_SUPPORT"),
        (translation > chính_sách["maximum_translation_over_image"], "EXCESSIVE_ALIGNMENT_TRANSLATION"),
        (rotation > chính_sách["maximum_alignment_rotation_degrees"], "EXCESSIVE_ALIGNMENT_ROTATION"),
    ]
    for failed, name in checks:
        if failed:
            reasons.append(name)
    metrics = {"ecc": căn.tương_quan_ecc, "background_delta_p90": p90, "sharpness_ratio": sharp_ratio,
               "alignment_method": căn.phương_pháp,
               "edge_retention_ratio": edge_ratio, "reference_edge_p75": reference_edge_p75,
               "blur_crosscheck": "LAPLACIAN_AND_REFERENCE_EDGES",
               "maximum_lab_shift": shift, "invalid_fraction_by_pocket": invalid,
               "translation_over_image": translation, "rotation_degrees": rotation,
               "illumination_fit": delta.bù_sáng}
    if căn.chẩn_đoán is not None:
        metrics["alignment_diagnostics"] = căn.chẩn_đoán
    return ChấtLượngẢnh(not reasons, tuple(reasons), metrics, tuple(warnings))
