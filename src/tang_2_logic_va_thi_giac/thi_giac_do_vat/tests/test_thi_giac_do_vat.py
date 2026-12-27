"""Kiem thu thuat toan thi giac do vat, chong bong do, chong doi trao va chong vat gia."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from src.dung_chung.types import (
    CameraCalibration,
    FiducialSpec,
    LoadCellReading,
    PocketSpec,
    PocketState,
    ReconciliationStatus,
    StorageMode,
    TransactionRequestV2,
)
from src.tang_2_logic_va_thi_giac.reconciliation import reconcile_bulk_load_cell_transaction
from src.tang_2_logic_va_thi_giac.service import QuantityControlServiceV2
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.change_detector import compare_before_after_pockets
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.geometry import (
    detect_and_rectify_fiducial,
    render_fiducial_tray_canvas,
)
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.material_verifier import (
    MaterialVerifierV2,
    OnnxEmbeddingBackend,
)
from src.tang_2_logic_va_thi_giac.thi_giac_do_vat.pocket_evaluator import (
    build_tray_profile_v2,
    inspect_tray_v2,
)
from src.tang_3_du_lieu_bao_mat.ledger import CustodyLedgerV2


def _rect_poly(x0: int, y0: int, x1: int, y1: int) -> tuple[tuple[int, int], ...]:
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _make_empty_tray(w: int = 800, h: int = 400, foam_bgr=(38, 40, 44)) -> np.ndarray:
    return np.full((h, w, 3), foam_bgr, dtype=np.uint8)


def _draw_tool(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, color=(190, 195, 200)) -> None:
    cv2.rectangle(img, (x0, y0), (x1, y1), color, -1)
    cv2.rectangle(img, (x0 + 4, y0 + 18), (x1 - 4, y1 - 18), (120, 130, 145), 2)


def _build_three_pocket_setup(w: int = 800, h: int = 400):
    pockets = [
        PocketSpec("P1", _rect_poly(100, 80, 190, 320), tool_sku="WRENCH_10"),
        PocketSpec("P2", _rect_poly(196, 80, 286, 320), tool_sku="WRENCH_12"),  # only 6 px gap from P1
        PocketSpec("P3", _rect_poly(360, 80, 450, 320), tool_sku="WRENCH_14"),
    ]
    empty = _make_empty_tray(w, h)
    # Paint recessed pocket floors slightly cyan to mimic foam cutout bottoms.
    for spec in pockets:
        pts = np.asarray(spec.polygon_px, dtype=np.int32)
        cv2.fillPoly(empty, [pts], (120, 95, 40))

    full = empty.copy()
    _draw_tool(full, 112, 95, 178, 305, color=(195, 200, 205))
    _draw_tool(full, 208, 95, 274, 305, color=(185, 195, 210))
    _draw_tool(full, 372, 95, 438, 305, color=(205, 198, 190))

    profile = build_tray_profile_v2(
        tray_id="TRAY_V2_SYNTH",
        empty_frames_rect=[empty],
        occupied_frames_rect=[full],
        pockets=pockets,
        px_per_mm=2.0,
        storage_mode=StorageMode.SLOT_TRAY,
    )
    return profile, empty, full


def _frame_with_states(empty: np.ndarray, occupied_map: dict[str, tuple[int, int, int, int]]) -> np.ndarray:
    frame = empty.copy()
    for x0, y0, x1, y1 in occupied_map.values():
        _draw_tool(frame, x0, y0, x1, y1)
    return frame


def test_sparse_dust_inside_vacant_pocket_does_not_false_alarm():
    profile, empty, _ = _build_three_pocket_setup()
    dusty = empty.copy()
    rng = np.random.default_rng(7)
    # Sprinkle 15 isolated 1-pixel dust specks inside P1 (would fail SW5 raw_inside_pixels == 0).
    xs = rng.integers(110, 180, size=15)
    ys = rng.integers(95, 305, size=15)
    for x, y in zip(xs, ys):
        dusty[int(y), int(x)] = (255, 255, 255)

    insp = inspect_tray_v2(profile, dusty)
    assert insp.quality_ok
    assert insp.pockets["P1"].state == PocketState.VACANT
    assert insp.pockets["P1"].core_coverage > 0.0
    assert insp.pockets["P1"].largest_cc_area_px <= 4


def test_adjacent_tools_6px_apart_are_never_merged():
    profile, _, full = _build_three_pocket_setup()
    insp = inspect_tray_v2(profile, full)
    assert insp.quality_ok
    assert insp.pockets["P1"].state == PocketState.OCCUPIED
    assert insp.pockets["P2"].state == PocketState.OCCUPIED
    assert insp.pockets["P3"].state == PocketState.OCCUPIED


def test_split_specular_chrome_tool_stays_single_occupied_pocket():
    profile, empty, full = _build_three_pocket_setup()
    specular = full.copy()
    # Carve a 32-px band matching the pocket floor color across the middle of tool P3.
    specular[184:216, 368:442] = empty[184:216, 368:442]

    insp = inspect_tray_v2(profile, specular)
    assert insp.quality_ok
    assert insp.pockets["P3"].state == PocketState.OCCUPIED


def test_stealth_one_for_one_swap_on_static_pocket_is_caught(tmp_path):
    profile, empty, full = _build_three_pocket_setup()
    ledger = CustodyLedgerV2(tmp_path / "ledger.sqlite3")
    service = QuantityControlServiceV2(ledger)
    service.register_profile(profile, {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "IN_SLOT"})

    # Operator declares borrowing P1, but secretly swaps P3 with a different object of identical silhouette.
    after = full.copy()
    cv2.fillPoly(after, [np.asarray(profile.pockets["P1"].polygon_px, dtype=np.int32)], (120, 95, 40))
    cv2.rectangle(after, (372, 95), (438, 305), (40, 120, 220), -1)
    for stripe_y in range(110, 295, 22):
        cv2.line(after, (376, stripe_y), (434, stripe_y + 8), (245, 240, 30), 4)

    corners = np.asarray([[0, 0], [799, 0], [799, 399], [0, 399]], dtype=np.float32)
    req = TransactionRequestV2("TX_SWAP_1", profile.tray_id, "OP_01", borrow_pockets=("P1",))
    decision, _ = service.process_slot_transaction(req, full, after, corners, corners)

    assert decision.status == ReconciliationStatus.UNDECLARED_SWAP_DETECTED
    assert "P3" in decision.undeclared_swaps
    assert not decision.ledger_committed
    assert ledger.get_pocket_states(profile.tray_id)["P1"] == "IN_SLOT"


def test_multi_pocket_simultaneous_borrow_and_return_commits_atomically(tmp_path):
    profile, empty, _ = _build_three_pocket_setup()
    ledger = CustodyLedgerV2(tmp_path / "ledger.sqlite3")
    service = QuantityControlServiceV2(ledger)
    service.register_profile(profile, {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "BORROWED"})

    before = _frame_with_states(empty, {
        "P1": (112, 95, 178, 305),
        "P2": (208, 95, 274, 305),
    })
    after = _frame_with_states(empty, {
        "P3": (372, 95, 438, 305),
    })
    corners = np.asarray([[0, 0], [799, 0], [799, 399], [0, 399]], dtype=np.float32)
    req = TransactionRequestV2(
        "TX_MULTI_1", profile.tray_id, "OP_42",
        borrow_pockets=("P1", "P2"), return_pockets=("P3",),
    )
    decision, telemetry = service.process_slot_transaction(req, before, after, corners, corners)

    assert decision.status == ReconciliationStatus.PASS
    assert decision.observed_borrowed == ("P1", "P2")
    assert decision.observed_returned == ("P3",)
    assert decision.ledger_committed is True
    assert decision.carousel_rotation_allowed is True
    assert decision.door_close_allowed is True
    assert not telemetry["idempotent_replay"]

    states = ledger.get_pocket_states(profile.tray_id)
    assert states == {"P1": "BORROWED", "P2": "BORROWED", "P3": "IN_SLOT"}

    # Idempotent replay returns exact same result without double-committing.
    replay, replay_tel = service.process_slot_transaction(req, before, after, corners, corners)
    assert replay.status == ReconciliationStatus.PASS
    assert replay.ledger_committed is True
    assert replay_tel["idempotent_replay"] is True


def test_pre_open_tampering_flags_discrepancy_without_blaming_operator(tmp_path):
    profile, empty, _ = _build_three_pocket_setup()
    ledger = CustodyLedgerV2(tmp_path / "ledger.sqlite3")
    service = QuantityControlServiceV2(ledger)
    service.register_profile(profile, {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "IN_SLOT"})

    # P3 is already missing before the operator opens the bay.
    before = _frame_with_states(empty, {"P1": (112, 95, 178, 305), "P2": (208, 95, 274, 305)})
    after = _frame_with_states(empty, {"P2": (208, 95, 274, 305)})
    corners = np.asarray([[0, 0], [799, 0], [799, 399], [0, 399]], dtype=np.float32)
    req = TransactionRequestV2("TX_PREOPEN_1", profile.tray_id, "OP_99", borrow_pockets=("P1",))
    decision, _ = service.process_slot_transaction(req, before, after, corners, corners)

    assert decision.status == ReconciliationStatus.PRE_OPEN_DISCREPANCY
    assert any(item.startswith("P3:") for item in decision.pre_open_discrepancies)
    assert not decision.ledger_committed
    summary = ledger.get_tray_summary(profile.tray_id)
    assert len(summary["discrepancies"]) == 1
    assert summary["discrepancies"][0]["status"] == ReconciliationStatus.PRE_OPEN_DISCREPANCY.value


def test_spillover_misalignment_and_loose_fod_block_carousel_rotation(tmp_path):
    profile, _, full = _build_three_pocket_setup()
    ledger = CustodyLedgerV2(tmp_path / "ledger.sqlite3")
    service = QuantityControlServiceV2(ledger)
    service.register_profile(profile, {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "IN_SLOT"})
    corners = np.asarray([[0, 0], [799, 0], [799, 399], [0, 399]], dtype=np.float32)

    # Case A: Tool P3 tilted / spilling outside pocket rim.
    tilted = full.copy()
    cv2.fillPoly(tilted, [np.asarray(profile.pockets["P3"].polygon_px, dtype=np.int32)], (120, 95, 40))
    pts = np.asarray([[350, 95], [405, 85], [478, 295], [420, 310]], dtype=np.int32)
    cv2.fillPoly(tilted, [pts], (210, 200, 195))
    dec_tilt, _ = service.process_slot_transaction(
        TransactionRequestV2("TX_TILT_1", profile.tray_id, "OP_01"), full, tilted, corners, corners,
    )
    assert dec_tilt.status == ReconciliationStatus.MECHANICAL_HAZARD
    assert dec_tilt.carousel_rotation_allowed is False
    assert dec_tilt.door_close_allowed is True
    assert dec_tilt.ledger_committed is False

    # Case B: Loose metallic bolt (FOD) resting outside all pockets on tray surface.
    with_fod = full.copy()
    cv2.rectangle(with_fod, (600, 180), (630, 210), (220, 220, 225), -1)
    dec_fod, _ = service.process_slot_transaction(
        TransactionRequestV2("TX_FOD_1", profile.tray_id, "OP_01"), full, with_fod, corners, corners,
    )
    assert dec_fod.status == ReconciliationStatus.FOD_DETECTED
    assert dec_fod.fod_count >= 1
    assert dec_fod.carousel_rotation_allowed is False
    assert dec_fod.door_close_allowed is True
    assert dec_fod.ledger_committed is False


def test_fiducial_apriltag_localization_under_perspective_and_lens_distortion():
    spec = FiducialSpec(
        tray_id="TRAY_TAG_01",
        tag_ids_tl_tr_br_bl=(10, 11, 12, 13),
        tray_width_mm=400.0,
        tray_height_mm=200.0,
        dictionary_name="DICT_APRILTAG_36h11",
        tag_margin_mm=20.0,
    )
    canonical = render_fiducial_tray_canvas(spec, (800, 400), tag_size_px=56, quiet_zone_px=12)
    src = np.asarray([[0, 0], [799, 0], [799, 399], [0, 399]], dtype=np.float32)
    dst = np.asarray([[140, 90], [920, 115], [960, 560], [95, 535]], dtype=np.float32)
    warp_m = cv2.getPerspectiveTransform(src, dst)
    cam_w, cam_h = 1080, 680
    perspective_img = cv2.warpPerspective(canonical, warp_m, (cam_w, cam_h), borderValue=(20, 20, 20))

    # Apply mild synthetic radial distortion via inverse remap.
    cam_k = np.asarray([[900.0, 0.0, cam_w / 2.0], [0.0, 900.0, cam_h / 2.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    dist = np.asarray([-0.14, 0.03, 0.0, 0.0, 0.0], dtype=np.float64)
    map1, map2 = cv2.initUndistortRectifyMap(cam_k, -dist, None, cam_k, (cam_w, cam_h), cv2.CV_32FC1)
    distorted = cv2.remap(perspective_img, map1, map2, cv2.INTER_LINEAR, borderValue=(20, 20, 20))

    cal = CameraCalibration(camera_matrix=cam_k, dist_coeffs=dist, image_size_wh=(cam_w, cam_h))
    rect = detect_and_rectify_fiducial(distorted, spec, (800, 400), camera_calibration=cal)
    assert rect.localization_method == "FIDUCIAL_TAGS"
    assert rect.decoded_tag_ids == (10, 11, 12, 13)
    assert rect.reprojection_error_px < 1.0
    assert rect.rectified_bgr.shape == (400, 800, 3)

    # Wrong expected tag ID must fail closed.
    wrong_spec = FiducialSpec("TRAY_WRONG", (10, 11, 12, 99), 400.0, 200.0, tag_margin_mm=20.0)
    with pytest.raises(ValueError, match="missing tag IDs"):
        detect_and_rectify_fiducial(distorted, wrong_spec, (800, 400), camera_calibration=cal)


def test_bulk_bin_load_cell_reconciliation():
    unit = 12.5
    tare = 250.0
    ok = reconcile_bulk_load_cell_transaction(
        "BULK_1", "BIN_M8", "OP_07",
        LoadCellReading(tare + 20 * unit + 0.5, tare, unit),
        LoadCellReading(tare + 17 * unit - 0.4, tare, unit),
        requested_delta=-3,
    )
    assert ok.status == ReconciliationStatus.PASS
    assert ok.ledger_committed is True

    ambig = reconcile_bulk_load_cell_transaction(
        "BULK_2", "BIN_M8", "OP_07",
        LoadCellReading(tare + 20 * unit, tare, unit),
        LoadCellReading(tare + 17.45 * unit, tare, unit),
        requested_delta=-3,
    )
    assert ambig.status == ReconciliationStatus.REVIEW_REQUIRED
    assert ambig.carousel_rotation_allowed is False
    assert ambig.ledger_committed is False

    fod = reconcile_bulk_load_cell_transaction(
        "BULK_3", "BIN_M8", "OP_07",
        LoadCellReading(tare + 20 * unit, tare, unit),
        LoadCellReading(tare + 17 * unit, tare, unit),
        requested_delta=-3, vision_fod_detected=True,
    )
    assert fod.status == ReconciliationStatus.FOD_DETECTED
    assert fod.carousel_rotation_allowed is False


def test_v2_real_workshop_test1_images():
    base = Path("scratch_crops/vision_debug/test1_setup")
    if not (base / "empty_rectified.png").is_file():
        pytest.skip("test1_setup rectified fixtures not present in this checkout")

    empty = cv2.imread(str(base / "empty_rectified.png"))
    setup_occ = cv2.imread(str(base / "set_up_hoc_co_vat_rectified.png"))
    one_tool = cv2.imread(str(base / "hoc_1_co_vat_rectified.png"))
    assert empty is not None and setup_occ is not None and one_tool is not None

    pockets = []
    for idx in (1, 2, 3):
        mask = cv2.imread(str(base / f"hốc_{idx:03d}_mask.png"), cv2.IMREAD_GRAYSCALE)
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        poly = cv2.approxPolyDP(max(cnts, key=cv2.contourArea), 2.0, True).reshape(-1, 2)
        pockets.append(PocketSpec(f"hoc_{idx:03d}", tuple((int(x), int(y)) for x, y in poly)))

    profile = build_tray_profile_v2("test1_real", [empty], [setup_occ], pockets, px_per_mm=2.0)
    insp_empty = inspect_tray_v2(profile, empty)
    insp_occ = inspect_tray_v2(profile, one_tool)
    diffs = compare_before_after_pockets(profile, empty, one_tool)

    assert insp_empty.quality_ok
    assert all(m.state == PocketState.VACANT for m in insp_empty.pockets.values())
    assert insp_occ.quality_ok
    assert insp_occ.pockets["hoc_001"].state == PocketState.OCCUPIED
    assert diffs["hoc_001"].suspected_swap is True


def test_cast_shadow_on_empty_pocket_is_rejected_as_shadow_not_object():
    profile, empty, _ = _build_three_pocket_setup()
    shadowed = empty.copy().astype(np.float32)
    # Build a soft 40% brightness drop shadow across half of empty pocket P1 (no hue/edge change).
    mask = np.zeros(empty.shape[:2], dtype=np.float32)
    cv2.rectangle(mask, (104, 150), (186, 315), 1.0, -1)
    soft = cv2.GaussianBlur(mask, (21, 21), 7.0)
    shadowed = np.clip(shadowed * (1.0 - 0.40 * soft[:, :, None]), 0, 255).astype(np.uint8)

    insp = inspect_tray_v2(profile, shadowed)
    assert insp.quality_ok
    assert insp.pockets["P1"].state == PocketState.VACANT


def test_material_spoofing_cardboard_cutout_same_silhouette_is_vetoed(tmp_path):
    profile, empty, _ = _build_three_pocket_setup()
    ledger = CustodyLedgerV2(tmp_path / "spoof.sqlite3")
    service = QuantityControlServiceV2(ledger)
    service.register_profile(profile, {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "BORROWED"})

    before = _frame_with_states(empty, {"P1": (112, 95, 178, 305), "P2": (208, 95, 274, 305)})
    # Return a brown cardboard cutout with the EXACT SAME bounding silhouette as the metallic tool.
    after = before.copy()
    _draw_tool(after, 372, 95, 438, 305, color=(65, 108, 155))  # BGR brown cardboard

    corners = np.asarray([[0, 0], [799, 0], [799, 399], [0, 399]], dtype=np.float32)
    req = TransactionRequestV2("TX_SPOOF_1", profile.tray_id, "OP_05", return_pockets=("P3",))
    decision, telemetry = service.process_slot_transaction(req, before, after, corners, corners)

    assert decision.status == ReconciliationStatus.MATERIAL_SPOOF_SUSPECTED
    assert "P3" in decision.spoof_pockets
    assert decision.ledger_committed is False
    assert telemetry["material_verify_ms"] >= 0.0
    assert ledger.get_pocket_states(profile.tray_id)["P3"] == "BORROWED"


def test_material_verifier_never_overrides_tier1_mechanical_hazard(tmp_path):
    profile, _, full = _build_three_pocket_setup()
    ledger = CustodyLedgerV2(tmp_path / "hazard_veto.sqlite3")
    service = QuantityControlServiceV2(ledger)
    service.register_profile(profile, {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "IN_SLOT"})
    corners = np.asarray([[0, 0], [799, 0], [799, 399], [0, 399]], dtype=np.float32)

    tilted = full.copy()
    cv2.fillPoly(tilted, [np.asarray(profile.pockets["P3"].polygon_px, dtype=np.int32)], (120, 95, 40))
    pts = np.asarray([[350, 95], [405, 85], [478, 295], [420, 310]], dtype=np.int32)
    cv2.fillPoly(tilted, [pts], (210, 200, 195))

    decision, _ = service.process_slot_transaction(
        TransactionRequestV2("TX_HAZ_1", profile.tray_id, "OP_01"), full, tilted, corners, corners,
    )
    assert decision.status == ReconciliationStatus.MECHANICAL_HAZARD
    assert decision.carousel_rotation_allowed is False
    assert decision.ledger_committed is False


def test_onnx_backend_fails_explicitly_when_model_missing(tmp_path):
    with pytest.raises((FileNotFoundError, RuntimeError)):
        OnnxEmbeddingBackend(tmp_path / "missing_mobilenetv3_int8.onnx")


def test_selective_tier2_skips_untouched_pockets_on_borrow(tmp_path):
    profile, empty, full = _build_three_pocket_setup()
    ledger = CustodyLedgerV2(tmp_path / "selective.sqlite3")
    service = QuantityControlServiceV2(ledger)
    service.register_profile(profile, {"P1": "IN_SLOT", "P2": "IN_SLOT", "P3": "IN_SLOT"})
    corners = np.asarray([[0, 0], [799, 0], [799, 399], [0, 399]], dtype=np.float32)

    borrowed_p1 = _frame_with_states(empty, {"P2": (208, 95, 274, 305), "P3": (372, 95, 438, 305)})
    dec_b, tel_b = service.process_slot_transaction(
        TransactionRequestV2("TX_SEL_BORROW", profile.tray_id, "OP_01", borrow_pockets=("P1",)),
        full, borrowed_p1, corners, corners,
    )
    assert dec_b.status == ReconciliationStatus.PASS
    assert tel_b["material_verified_pockets"] == []

    dec_r, tel_r = service.process_slot_transaction(
        TransactionRequestV2("TX_SEL_RETURN", profile.tray_id, "OP_01", return_pockets=("P1",)),
        borrowed_p1, full, corners, corners,
    )
    assert dec_r.status == ReconciliationStatus.PASS
    assert tel_r["material_verified_pockets"] == ["P1"]
