"""Compact cache and dynamic windows must preserve full-frame measurements."""

from dataclasses import asdict, replace
from copy import deepcopy

import cv2
import numpy as np
import pytest

from tests.test_luong_nhe import scene
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.chuẩn_bị_setup import chuẩn_bị_setup
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.luồng_kiểm_tra import kiểm_tra_theo_setup, _assign
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.ánh_sáng_từng_hốc import _vành_quanh_hốc
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.ánh_sáng_từng_hốc import kiểm_tra_ánh_sáng_hốc
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.hồ_sơ_setup import HồSơSetup, mã_ảnh
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.bằng_chứng_vùng import đo_bằng_chứng_vùng
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.đo_hiệu_năng import byte_mảng_giữ_lại
from src.ai_vision.các_mô_đun.tách_nền_khay.bù_ánh_sáng import bù_ánh_sáng
from src.ai_vision.các_mô_đun.tách_nền_khay.chênh_lệch_cố_định import MẫuNềnCốĐịnh, tách_theo_nền_cố_định
from src.ai_vision.các_mô_đun.tách_nền_khay.phát_hiện_vật_toàn_khay import BộPhátHiệnVậtToànKhay
from src.ai_vision.các_mô_đun.trích_xuất_hình_học.đo_phủ_kích_thước import đo_phủ_kích_thước, _hộp_phân_vị
from src.ai_vision.preprocessing.vùng_ảnh import lát_cắt_vùng


def _without_alignment_timing(value):
    """Keep all evidence/warp/decisions; only wall-clock samples vary per run."""
    result = deepcopy(value)
    diagnostic = result.get("số_đo", {}).get("alignment_diagnostics") if isinstance(result, dict) else None
    if diagnostic is not None:
        diagnostic.pop("elapsed_ms", None)
        for stage in diagnostic.get("stages", []):
            stage.pop("stage_ms", None)
    return result


def test_cache_is_compact_readonly_and_preserves_float_cache_outputs(scene):
    _, frame, setup, _ = scene
    prepared = chuẩn_bị_setup(setup)
    assert prepared.lab_nền.dtype == prepared.blurred_gray_nền.dtype == np.uint8
    assert not prepared.lab_nền.flags.writeable and not prepared.blurred_gray_nền.flags.writeable
    light = setup.chính_sách["illumination"]
    radius = max(1, round(min(frame.shape[:2]) * light["ring_width_fraction"]))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (radius * 2 + 1,) * 2)
    full_rings = {key: _vành_quanh_hốc(mask, kernel, radius) for key, mask in prepared.setup.masks_hốc.items()}
    legacy = replace(prepared, lab_nền=prepared.lab_nền.astype(np.float32),
                     blurred_gray_nền=prepared.blurred_gray_nền.astype(np.float32),
                     local_rings=full_rings, local_windows=None)
    assert prepared.retained_array_bytes < byte_mảng_giữ_lại(legacy)
    for key, ring in prepared.local_rings.items():
        assert not ring.flags.writeable
        assert ring.nbytes < full_rings[key].nbytes
        np.testing.assert_array_equal(ring, full_rings[key][lát_cắt_vùng(prepared.local_windows[key])])
    for image in (frame, setup.nền.ảnh_nền, np.clip(frame.astype(float) * .9, 0, 255).astype(np.uint8)):
        compact = kiểm_tra_theo_setup(prepared.setup, image, setup.id_setup, "chan_doan", prepared)
        baseline = kiểm_tra_theo_setup(legacy.setup, image, setup.id_setup, "chan_doan", legacy)
        for key in ("quality", "quality_by_pocket", "pockets", "tray_state", "summary", "illumination"):
            assert _without_alignment_timing(compact.báo_cáo[key]) == _without_alignment_timing(baseline.báo_cáo[key])
        for key in ("mask_lõi", "mask_hợp_lệ", "mask_thô", "delta_lab", "ảnh_đã_căn", "ảnh_đã_bù"):
            np.testing.assert_array_equal(getattr(compact, key), getattr(baseline, key))


def test_unsigned_lab_cache_has_signed_subtraction():
    base = np.full((12, 15, 3), (10, 30, 50), np.uint8)
    current = np.full(base.shape, (200, 220, 240), np.float32)
    stable = np.ones(base.shape[:2], bool)
    compact, meta = bù_ánh_sáng(base, current, stable)
    reference, expected = bù_ánh_sáng(base.astype(np.float32), current, stable)
    assert meta == expected and meta["shift_lab"] == [-190.0] * 3
    np.testing.assert_array_equal(compact, reference)


@pytest.mark.parametrize("position", [(0, 0), (320, 0), (0, 180), (320, 180), (140, 70)])
def test_local_ncc_window_preserves_full_frame_border_support(scene, position):
    _, _, template, _ = scene
    rng = np.random.default_rng(120)
    base = rng.integers(30, 210, (280, 400, 3), np.uint8)
    current = cv2.warpAffine(base, np.float32([[1, 0, 1], [0, 1, -1]]), (400, 280))
    mask = np.zeros(base.shape[:2], np.uint8)
    x, y = position
    mask[y:y + 100, x:x + 80] = 255
    background = MẫuNềnCốĐịnh(base, np.full(mask.shape, 12, np.float32), cv2.bitwise_not(mask), 1)
    setup = HồSơSetup("edge", background, {"pocket": mask}, {}, mã_ảnh(current), template.chính_sách)
    prepared = chuẩn_bị_setup(setup)
    valid = np.full(mask.shape, 255, np.uint8)
    valid[0] = valid[-1] = valid[:, 0] = valid[:, -1] = 0
    delta = tách_theo_nền_cố_định(background, current, valid, setup.chính_sách["illumination"])
    full = kiểm_tra_ánh_sáng_hốc(background, current, delta, valid, setup.masks_hốc, setup.chính_sách["illumination"])
    compact = kiểm_tra_ánh_sáng_hốc(prepared.setup.nền, current, delta, valid, prepared.setup.masks_hốc,
                                  setup.chính_sách["illumination"], prepared)
    assert compact == full


def _full_evidence(raw, dense, pocket, policy):
    _, _, w, h = cv2.boundingRect(pocket)
    radius = max(1, round(min(w, h) * policy["edge_width_fraction"]))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (radius * 2 + 1,) * 2)
    inner, expanded = cv2.erode(pocket, kernel) > 0, cv2.dilate(pocket, kernel) > 0
    boundary, outer = expanded & ~inner, expanded & ~(pocket > 0)
    near, edge = int(np.count_nonzero((dense > 0) & expanded)), int(np.count_nonzero((dense > 0) & boundary))
    fraction = edge / max(near, 1)
    return {"edge_radius_px": radius, "raw_inside_pixels": int(np.count_nonzero((raw > 0) & (pocket > 0))),
            "dense_inside_pixels": int(np.count_nonzero((dense > 0) & (pocket > 0))),
            "inner_core_pixels": int(np.count_nonzero((dense > 0) & inner)), "boundary_pixels": edge,
            "near_outside_pixels": int(np.count_nonzero((dense > 0) & outer)),
            "boundary_fraction_of_nearby_change": fraction,
            "edge_dominated": bool(near and fraction >= policy["edge_dominance_fraction"]),
            "interpretation": "EVIDENCE_ONLY_NOT_NOISE_REMOVAL"}


@pytest.mark.parametrize("position", [(0, 0), (130, 0), (0, 85), (130, 85), (50, 30)])
def test_evidence_window_matches_full_frame_at_image_edges(position):
    rng = np.random.default_rng(75)
    pocket = np.zeros((150, 210), np.uint8)
    x, y = position
    pocket[y:y + 65, x:x + 80] = 255
    pocket[y + 20:y + 35, x + 25:x + 40] = 0
    raw = np.uint8(rng.random(pocket.shape) > .6) * 255
    dense = np.uint8(rng.random(pocket.shape) > .8) * 255
    policy = {"edge_width_fraction": .12, "edge_dominance_fraction": .8}
    assert đo_bằng_chứng_vùng(raw, dense, pocket, policy) == _full_evidence(raw, dense, pocket, policy)


@pytest.mark.parametrize("tail", [0, .005, .1])
@pytest.mark.parametrize("kind", ["fragmented", "outside", "edge", "empty"])
def test_cropped_span_is_full_frame_measurement_not_pocket_clipping(tail, kind):
    pocket = np.zeros((170, 250), np.uint8)
    pocket[40:150, 60:160] = 255
    mask = np.zeros_like(pocket)
    if kind == "fragmented":
        mask[30:70, 45:100] = 255
        mask[110:145, 140:210] = 255
    elif kind == "outside":
        mask[5:25, 210:245] = 255
    elif kind == "edge":
        mask[0:65, 0:80] = 255
    result = asdict(đo_phủ_kích_thước(mask, pocket, tail))
    core, inside = mask > 0, (mask > 0) & (pocket > 0)
    assert result["hộp_vật"] == _hộp_phân_vị(core, tail)
    assert result["hộp_phần_trong_hốc"] == _hộp_phân_vị(inside, tail)
    total = int(np.count_nonzero(core))
    assert result["pixel_vật"] == total
    assert result["tỷ_lệ_pixel_ngoài_hốc"] == (float(np.count_nonzero(core & ~(pocket > 0)) / total) if total else 0.0)
    assert result["chạm_biên_ảnh"] == bool(np.any(core[0]) or np.any(core[-1]) or np.any(core[:, 0]) or np.any(core[:, -1]))


def test_candidate_assignment_uses_all_changed_pixels_including_outside(scene):
    _, _, setup, _ = scene
    dense = np.zeros_like(setup.nền.mask_ổn_định)
    dense[40:90, 105:150] = 255
    objects = BộPhátHiệnVậtToànKhay().phát_hiện(dense, setup.masks_hốc)
    policy = setup.chính_sách["pocket"]
    assigned, ambiguous, unassigned = _assign(objects, setup.masks_hốc, policy)
    for candidate in objects.các_vật:
        overlap = {key: np.count_nonzero((candidate.mask_lõi > 0) & (mask > 0)) / candidate.pixel_lõi
                   for key, mask in setup.masks_hốc.items()}
        best = max(overlap, key=overlap.get)
        assert candidate in assigned[best] if overlap[best] >= policy["minimum_assignment_fraction"] else candidate.id_vật in unassigned
    assert not ambiguous
