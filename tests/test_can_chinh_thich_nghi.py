"""Adaptive ECC never trades verification or downstream quality for latency."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from src.ai_vision.các_mô_đun.tách_nền_khay.căn_chỉnh_thích_nghi import (
    DEFAULT_OPTIONS, _options, ecc_thích_nghi,
)
from src.ai_vision.các_mô_đun.tách_nền_khay.đánh_giá_căn_chỉnh import (
    chia_nền_kiểm_chứng, đánh_giá_warp, khoảng_cách_warp,
)
from src.ai_vision.các_mô_đun.kiểm_tra_theo_setup.luồng_kiểm_tra import (
    _aligner, kiểm_tra_theo_setup, tạo_setup,
)


def texture(shape=(320, 420), seed=21):
    rng = np.random.default_rng(seed)
    return cv2.GaussianBlur(rng.integers(20, 230, shape, np.uint8), (7, 7), 0)


@pytest.mark.parametrize("shape", [(320, 420), (321, 421), (64, 9000)])
def test_held_out_tiles_are_disjoint_distributed_and_do_not_mutate_mask(shape):
    mask = np.full(shape, 255, np.uint8)
    mask.setflags(write=False)
    fit, held = chia_nền_kiểm_chứng(mask)
    assert not np.any((fit > 0) & held)
    assert np.all((fit > 0) | held)
    assert not np.any(held[[0, -1]]) and not np.any(held[:, [0, -1]])
    assert .15 < np.mean(held) < .25
    assert np.all(mask == 255)
    tile = max(16, min(shape) // 20)
    expected = ((np.arange(shape[0])[:, None] // tile
                 + 2 * (np.arange(shape[1])[None, :] // tile)) % 5 == 0)
    expected[[0, -1], :] = False
    expected[:, [0, -1]] = False
    assert np.array_equal(held, expected)


@pytest.mark.parametrize("shape,translation,angle", [
    ((320, 420), (0, 0), 0), ((321, 421), (2, -1), .4),
    ((320, 420), (-3, 2), -.6),
])
def test_known_geometry_is_recovered_and_requires_multiple_stages(shape, translation, angle):
    base = texture(shape)
    h, w = shape
    expected = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1).astype(np.float32)
    expected[:, 2] += translation
    current = cv2.warpAffine(base, expected, (w, h))
    stable = np.zeros(shape, np.uint8)
    stable[12:-12, 12:-12] = 255
    score, warp, report = ecc_thích_nghi(base, current, stable)
    assert report["verified"], report
    assert score >= .9
    assert report["iteration_budget_used"] >= 10
    assert len(report["stages"]) >= 2
    assert khoảng_cách_warp(warp, expected, shape) < .5
    assert report["verification"]["accepted"]


@pytest.mark.parametrize("angle,shift", [(0, (.03125, .0625)), (.6, (3., -1.)), (-1.3, (-2.1, .7))])
def test_verification_support_matches_existing_float_interpolation_contract(angle, shift):
    base = texture((201, 251))
    _, held = chia_nền_kiểm_chứng(np.full(base.shape, 255, np.uint8))
    warp = cv2.getRotationMatrix2D((125., 100.), angle, 1).astype(np.float32)
    warp[:, 2] += shift
    old_support = cv2.warpAffine(np.ones(base.shape, np.float32), warp, (251, 201),
        flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP) >= .999
    report = đánh_giá_warp(base, base, held, warp, DEFAULT_OPTIONS, .9, .8)
    assert report["valid_support_fraction"] == np.count_nonzero(held & old_support) / np.count_nonzero(held)


@pytest.mark.parametrize("kind", ["flat", "unrelated", "local_change", "sparse"])
def test_insufficient_or_changed_background_never_verifies(kind):
    base = texture()
    current = base.copy()
    stable = np.full(base.shape, 255, np.uint8)
    if kind == "flat":
        base[:] = current[:] = 100
    elif kind == "unrelated":
        current = texture(seed=39)
    elif kind == "local_change":
        current[:160, :210] = texture((160, 210), seed=59)
    else:
        stable[:] = 0
        stable[60:62, 80:120] = 255
    _, _, report = ecc_thích_nghi(base, current, stable, {"maximum_elapsed_ms": 5000.})
    assert not report["verified"]


def test_high_optimizer_score_cannot_override_held_out_disagreement(monkeypatch):
    base, current = texture(), texture(seed=61)
    monkeypatch.setattr(cv2, "findTransformECC", lambda a, b, warp, *args, **kw: (.999, warp))
    _, _, report = ecc_thích_nghi(base, current, None, {"maximum_iterations": 10})
    assert not report["verified"]
    assert all(not stage["accepted"] for stage in report["stages"])


def test_low_optimizer_score_cannot_be_replaced_by_high_spatial_score(monkeypatch):
    base = texture()
    monkeypatch.setattr(cv2, "findTransformECC", lambda a, b, warp, *args, **kw: (.89, warp))
    score, _, report = ecc_thích_nghi(base, base, None, {"maximum_iterations": 10})
    assert score == .89 and not report["verified"]
    assert report["verification"]["correlation"] > .99


def test_best_verified_candidate_is_preserved_when_later_stage_degrades(monkeypatch):
    base = texture()
    calls = []

    def optimize(_base, _current, warp, _mode, criteria, inputMask):
        calls.append(criteria[1])
        warp[0, 2] = 0. if len(calls) == 1 else .1
        return .98, warp

    monkeypatch.setattr(cv2, "findTransformECC", optimize)
    _, warp, report = ecc_thích_nghi(base, base, None)
    assert report["verified"] and report["selected_stage"] == 1
    assert warp[0, 2] == 0.
    assert calls == [5, 5]


def test_nonstable_stages_require_more_than_two_batches(monkeypatch):
    base = texture()
    shifts = iter((.8, 0., .1))

    def optimize(a, b, warp, *args, **kw):
        warp[0, 2] = next(shifts)
        return .98, warp

    monkeypatch.setattr(cv2, "findTransformECC", optimize)
    _, _, report = ecc_thích_nghi(base, base, None)
    assert report["verified"] and len(report["stages"]) == 3
    assert report["iteration_budget_used"] == 15
    assert report["selected_stage"] == 2


def test_persistent_pose_oscillation_never_verifies(monkeypatch):
    base = texture()
    calls = []

    def optimize(a, b, warp, *args, **kw):
        calls.append(True)
        warp[0, 2] = .8 if len(calls) % 2 else 0.
        return .98, warp

    monkeypatch.setattr(cv2, "findTransformECC", optimize)
    _, _, report = ecc_thích_nghi(base, base, None, {"maximum_elapsed_ms": 5000.})
    assert not report["verified"] and report["iteration_budget_used"] == 30
    assert report["stop_reason"] == "ITERATION_BUDGET_EXHAUSTED"


def test_custom_ecc_threshold_is_not_relaxed(monkeypatch):
    base = texture()
    monkeypatch.setattr(cv2, "findTransformECC", lambda a, b, warp, *args, **kw: (.93, warp))
    _, _, report = ecc_thích_nghi(base, base, None, {"maximum_iterations": 10}, {"minimum_ecc": .95})
    assert not report["verified"]


def test_geometry_outside_profile_limits_cannot_verify(monkeypatch):
    base = texture()
    warp = np.float32([[1, 0, 2], [0, 1, 0]])
    current = cv2.warpAffine(base, warp, (420, 320))
    monkeypatch.setattr(cv2, "findTransformECC", lambda *args, **kw: (.99, warp.copy()))
    _, _, report = ecc_thích_nghi(base, current, None, {"maximum_iterations": 10},
                                {"maximum_translation_over_image": .001})
    assert not report["verified"]
    assert all(not stage["geometry_within_policy"] for stage in report["stages"])


@pytest.mark.parametrize("failure", ["iteration", "time", "exception", "score_nan", "warp_nan"])
def test_unfinished_or_invalid_optimizer_never_verifies(monkeypatch, failure):
    base = texture()

    def optimize(a, b, warp, *args, **kw):
        if failure == "exception":
            raise cv2.error("simulated native failure")
        if failure == "warp_nan":
            warp[0, 2] = np.nan
        return (np.nan if failure == "score_nan" else .99), warp

    monkeypatch.setattr(cv2, "findTransformECC", optimize)
    options = {"maximum_iterations": 5} if failure == "iteration" else {"maximum_elapsed_ms": .000001}
    _, warp, report = ecc_thích_nghi(base, base, None, options)
    assert not report["verified"]
    assert np.isfinite(warp).all()
    json.dumps(report, allow_nan=False)
    assert report["stop_reason"] in (
        "ITERATION_BUDGET_EXHAUSTED", "TIME_BUDGET_EXHAUSTED", "ECC_STAGE_FAILED", "NONFINITE_OPTIMIZER_RESULT")


@pytest.mark.parametrize("options", [
    {"stage_iterations": 0}, {"stage_iterations": True}, {"maximum_iterations": 3},
    {"minimum_supported_regions": 5}, {"minimum_valid_support_fraction": 1.1},
    {"epsilon": "bad"}, {"epsilon": np.nan}, {"not_an_option": 1},
])
def test_invalid_adaptive_configuration_rejected(options):
    with pytest.raises(ValueError):
        _options(options)


def test_old_profile_uses_adaptive_but_explicit_legacy_policy_is_preserved():
    policy = {"quality": {"minimum_ecc": .93}}
    assert _aligner(policy).method == "ECC_EUCLIDEAN_ADAPTIVE"
    assert _aligner(policy).quality_policy["minimum_ecc"] == .93
    policy["alignment"] = {"method": "ECC_EUCLIDEAN"}
    assert _aligner(policy).method == "ECC_EUCLIDEAN"


def test_unverified_alignment_stops_downstream_pocket_decisions():
    gray = texture((240, 360))
    base = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    occupied = base.copy()
    occupied[65:175, 110:150] = (30, 80, 230)
    mask = np.zeros(gray.shape, np.uint8)
    mask[40:200, 80:180] = 255
    policy = json.loads(Path("config/các_mô_đun/kiểm_tra_theo_setup.json").read_text(encoding="utf-8"))
    setup = tạo_setup("bounded", [base], occupied, {"p1": mask}, policy)
    limited = deepcopy(policy)
    limited["alignment"]["adaptive"]["maximum_iterations"] = 5
    result = kiểm_tra_theo_setup(replace(setup, chính_sách=limited), occupied, "bounded")
    assert not result.báo_cáo["quality"]["đạt"]
    assert "UNVERIFIED_ALIGNMENT" in result.báo_cáo["quality"]["lý_do"]
    assert all(p["state"] == "CAN_XAC_NHAN_ANH" for p in result.báo_cáo["pockets"])
    assert "objects_assignment" not in result.báo_cáo["performance"]["stage_ms"]
    assert result.báo_cáo["production_ready"] is False
