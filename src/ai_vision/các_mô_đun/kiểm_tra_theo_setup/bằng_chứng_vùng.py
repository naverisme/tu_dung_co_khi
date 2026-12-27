"""Describe edge/core/outside changes without deleting potential small objects."""

import cv2
import numpy as np
from src.ai_vision.preprocessing.vùng_ảnh import cửa_sổ_mask, lát_cắt_vùng


def đo_bằng_chứng_vùng(raw: np.ndarray, dense: np.ndarray, pocket: np.ndarray,
                       policy: dict) -> dict:
    _, _, width, height = cv2.boundingRect(pocket)
    radius = max(1, round(min(width, height) * policy["edge_width_fraction"]))
    if np.any(pocket):
        window = lát_cắt_vùng(cửa_sổ_mask(pocket, radius))
        raw, dense, pocket = raw[window], dense[window], pocket[window]
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1,) * 2)
    inner = cv2.erode(pocket, kernel) > 0
    expanded = cv2.dilate(pocket, kernel) > 0
    boundary = expanded & ~inner
    outer = expanded & ~(pocket > 0)
    inside_count = int(np.count_nonzero((dense > 0) & (pocket > 0)))
    near_count = int(np.count_nonzero((dense > 0) & expanded))
    edge_count = int(np.count_nonzero((dense > 0) & boundary))
    fraction = edge_count / max(1, near_count)
    return {
        "edge_radius_px": radius,
        "raw_inside_pixels": int(np.count_nonzero((raw > 0) & (pocket > 0))),
        "dense_inside_pixels": inside_count,
        "inner_core_pixels": int(np.count_nonzero((dense > 0) & inner)),
        "boundary_pixels": edge_count,
        "near_outside_pixels": int(np.count_nonzero((dense > 0) & outer)),
        "boundary_fraction_of_nearby_change": fraction,
        "edge_dominated": bool(near_count and fraction >= policy["edge_dominance_fraction"]),
        "interpretation": "EVIDENCE_ONLY_NOT_NOISE_REMOVAL",
    }
