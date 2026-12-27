"""Pure 3-way conservation reconciliation for slot trays and bulk load-cell bins."""

from time import perf_counter

from src.dung_chung.types import (
    LoadCellReading,
    MaterialVerificationResult,
    PocketState,
    ReconciliationDecisionV2,
    ReconciliationStatus,
    StaticPocketDiff,
    TransactionRequestV2,
    TrayInspectionV2,
)


def reconcile_slot_transaction(
    request: TransactionRequestV2,
    ledger_states: dict[str, str],
    before_inspection: TrayInspectionV2,
    after_inspection: TrayInspectionV2,
    static_diffs: dict[str, StaticPocketDiff],
    material_results: dict[str, MaterialVerificationResult] | None = None,
) -> ReconciliationDecisionV2:
    """Validate mechanical safety, pre-open ledger integrity, multi-pocket delta, and anti-swap."""
    started = perf_counter()
    if request.mode not in ("DECLARED", "AUTO_DETECT"):
        raise ValueError(f"Unsupported transaction mode '{request.mode}'.")
    borrow_set = set(request.borrow_pockets)
    return_set = set(request.return_pockets)
    if borrow_set & return_set:
        raise ValueError(f"Pockets cannot be in both borrow and return sets: {sorted(borrow_set & return_set)}.")
    known_pockets = set(before_inspection.pockets) & set(after_inspection.pockets)
    unknown = (borrow_set | return_set) - known_pockets
    if unknown:
        raise ValueError(f"Transaction references unknown pockets: {sorted(unknown)}.")
    missing_ledger = known_pockets - set(ledger_states)
    if missing_ledger:
        return ReconciliationDecisionV2(
            status=ReconciliationStatus.LEDGER_ERROR,
            transaction_id=request.transaction_id, tray_id=request.tray_id, operator_id=request.operator_id,
            observed_borrowed=(), observed_returned=(), pre_open_discrepancies=(),
            undeclared_swaps=(), hazard_pockets=(), fod_count=len(after_inspection.fod_detections),
            review_pockets=(), door_close_allowed=True, carousel_rotation_allowed=False,
            ledger_committed=False,
            reasons=(f"MISSING_LEDGER_STATES:{','.join(sorted(missing_ledger))}",),
            elapsed_ms=(perf_counter() - started) * 1000.0,
        )

    hazards = tuple(sorted(
        pid for pid, m in after_inspection.pockets.items() if m.state == PocketState.MISALIGNED_HAZARD
    ))
    fod_count = len(after_inspection.fod_detections)
    review_pockets = tuple(sorted({
        *(pid for pid, m in before_inspection.pockets.items() if m.state == PocketState.REVIEW_REQUIRED),
        *(pid for pid, m in after_inspection.pockets.items() if m.state == PocketState.REVIEW_REQUIRED),
    }))

    def make_decision(
        status: ReconciliationStatus,
        *,
        observed_borrowed: tuple[str, ...] = (),
        observed_returned: tuple[str, ...] = (),
        pre_open: tuple[str, ...] = (),
        swaps: tuple[str, ...] = (),
        spoof: tuple[str, ...] = (),
        carousel_ok: bool = True,
        commit: bool = False,
        reasons: tuple[str, ...] = (),
    ) -> ReconciliationDecisionV2:
        return ReconciliationDecisionV2(
            status=status,
            transaction_id=request.transaction_id,
            tray_id=request.tray_id,
            operator_id=request.operator_id,
            observed_borrowed=observed_borrowed,
            observed_returned=observed_returned,
            pre_open_discrepancies=pre_open,
            undeclared_swaps=swaps,
            hazard_pockets=hazards,
            fod_count=fod_count,
            review_pockets=review_pockets,
            door_close_allowed=True,
            carousel_rotation_allowed=carousel_ok,
            ledger_committed=commit,
            reasons=reasons,
            elapsed_ms=(perf_counter() - started) * 1000.0,
            spoof_pockets=spoof,
        )

    # 1. Mechanical safety gates ALWAYS take highest priority.
    if hazards:
        return make_decision(
            ReconciliationStatus.MECHANICAL_HAZARD,
            carousel_ok=False, commit=False,
            reasons=("MISALIGNED_OR_SPILLING_TOOL",),
        )
    if fod_count > 0:
        return make_decision(
            ReconciliationStatus.FOD_DETECTED,
            carousel_ok=False, commit=False,
            reasons=(f"FOD_OBJECTS_ON_SURFACE:{fod_count}",),
        )

    # 2. Image quality / hysteresis uncertainty fails closed.
    if not before_inspection.quality_ok or not after_inspection.quality_ok or review_pockets:
        q_reasons = tuple(before_inspection.quality_reasons) + tuple(after_inspection.quality_reasons)
        return make_decision(
            ReconciliationStatus.REVIEW_REQUIRED,
            carousel_ok=False, commit=False,
            reasons=q_reasons or ("POCKET_STATE_UNCERTAIN",),
        )

    # 3. Pre-open ledger integrity check (never blame current operator for prior loss).
    pre_open_issues = []
    for pid in sorted(known_pockets):
        expected = ledger_states[pid]
        observed = before_inspection.pockets[pid].state
        if expected == "IN_SLOT" and observed != PocketState.OCCUPIED:
            pre_open_issues.append(f"{pid}:LEDGER_IN_SLOT_BUT_BEFORE_{observed.value}")
        elif expected == "BORROWED" and observed != PocketState.VACANT:
            pre_open_issues.append(f"{pid}:LEDGER_BORROWED_BUT_BEFORE_{observed.value}")
        elif expected not in ("IN_SLOT", "BORROWED"):
            pre_open_issues.append(f"{pid}:UNKNOWN_LEDGER_STATE_{expected}")
    if pre_open_issues:
        return make_decision(
            ReconciliationStatus.PRE_OPEN_DISCREPANCY,
            pre_open=tuple(pre_open_issues),
            carousel_ok=True, commit=False,
            reasons=("PRE_OPEN_LEDGER_MISMATCH",),
        )

    # 4. Observe multi-pocket transitions.
    observed_borrowed = tuple(sorted(
        pid for pid in known_pockets
        if before_inspection.pockets[pid].state == PocketState.OCCUPIED
        and after_inspection.pockets[pid].state == PocketState.VACANT
    ))
    observed_returned = tuple(sorted(
        pid for pid in known_pockets
        if before_inspection.pockets[pid].state == PocketState.VACANT
        and after_inspection.pockets[pid].state == PocketState.OCCUPIED
    ))
    transitioned = set(observed_borrowed) | set(observed_returned)

    # 5. Anti-swap check on every non-vacant pocket that did not change occupancy state.
    swaps = tuple(sorted(
        pid for pid in known_pockets - transitioned
        if pid in static_diffs and static_diffs[pid].suspected_swap
        and after_inspection.pockets[pid].state != PocketState.VACANT
    ))

    wrong_tools = tuple(sorted(
        pid for pid, m in after_inspection.pockets.items() if m.state == PocketState.WRONG_TOOL_OR_SIZE
    ))
    if wrong_tools:
        if swaps and set(wrong_tools) <= set(swaps):
            return make_decision(
                ReconciliationStatus.UNDECLARED_SWAP_DETECTED,
                observed_borrowed=observed_borrowed, observed_returned=observed_returned,
                swaps=swaps, carousel_ok=True, commit=False,
                reasons=tuple(f"WRONG_AND_SWAPPED:{p}" for p in wrong_tools),
            )
        return make_decision(
            ReconciliationStatus.QUANTITY_MISMATCH,
            observed_borrowed=observed_borrowed, observed_returned=observed_returned,
            swaps=swaps, carousel_ok=True, commit=False,
            reasons=tuple(f"WRONG_TOOL_OR_SIZE:{p}" for p in wrong_tools),
        )

    if request.mode == "DECLARED":
        if set(observed_borrowed) != borrow_set or set(observed_returned) != return_set:
            return make_decision(
                ReconciliationStatus.QUANTITY_MISMATCH,
                observed_borrowed=observed_borrowed, observed_returned=observed_returned,
                swaps=swaps, carousel_ok=True, commit=False,
                reasons=("OBSERVED_TRANSITION_MISMATCHES_DECLARED_INTENT",),
            )
    elif not request.operator_authenticated:
        return make_decision(
            ReconciliationStatus.REVIEW_REQUIRED,
            observed_borrowed=observed_borrowed, observed_returned=observed_returned,
            swaps=swaps, carousel_ok=False, commit=False,
            reasons=("AUTO_DETECT_REQUIRES_AUTHENTICATED_OPERATOR",),
        )

    if swaps:
        return make_decision(
            ReconciliationStatus.UNDECLARED_SWAP_DETECTED,
            observed_borrowed=observed_borrowed, observed_returned=observed_returned,
            swaps=swaps, carousel_ok=True, commit=False,
            reasons=tuple(f"STATIC_POCKET_CHANGED:{p}" for p in swaps),
        )

    # 6. Tier-2 Material anti-spoofing veto (never overrides Tier-1 safety gates).
    if material_results:
        spoof_pockets = tuple(sorted(
            pid for pid, res in material_results.items()
            if pid in after_inspection.pockets
            and after_inspection.pockets[pid].state == PocketState.OCCUPIED
            and not res.passed
        ))
        if spoof_pockets:
            return make_decision(
                ReconciliationStatus.MATERIAL_SPOOF_SUSPECTED,
                observed_borrowed=observed_borrowed, observed_returned=observed_returned,
                spoof=spoof_pockets, carousel_ok=True, commit=False,
                reasons=tuple(f"MATERIAL_SPOOF:{p}" for p in spoof_pockets),
            )

    return make_decision(
        ReconciliationStatus.PASS,
        observed_borrowed=observed_borrowed, observed_returned=observed_returned,
        carousel_ok=True, commit=True,
        reasons=(),
    )


def _snap_load_cell_count(reading: LoadCellReading, label: str) -> tuple[int | None, str | None]:
    if reading.unit_weight_grams <= 0:
        raise ValueError(f"{label}: unit_weight_grams must be positive.")
    if not (0.0 < reading.tolerance_fraction < 0.5):
        raise ValueError(f"{label}: tolerance_fraction must be strictly between 0 and 0.5.")
    net_grams = reading.weight_grams - reading.tare_grams
    if net_grams < -reading.unit_weight_grams * reading.tolerance_fraction:
        return None, f"{label}_NEGATIVE_NET_WEIGHT:{net_grams:.3f}g"
    raw_count = net_grams / reading.unit_weight_grams
    snapped = int(round(raw_count))
    residual = abs(raw_count - snapped)
    if snapped < 0 or residual > reading.tolerance_fraction:
        return None, f"{label}_WEIGHT_AMBIGUOUS:{raw_count:.3f}"
    return snapped, None


def reconcile_bulk_load_cell_transaction(
    transaction_id: str,
    tray_id: str,
    operator_id: str,
    before_reading: LoadCellReading,
    after_reading: LoadCellReading,
    requested_delta: int,
    vision_fod_detected: bool = False,
    vision_sku_verified: bool | None = True,
) -> ReconciliationDecisionV2:
    """Validate homogeneous bulk-bin quantity change using load-cell ground truth."""
    started = perf_counter()

    def build(status: ReconciliationStatus, carousel_ok: bool, commit: bool, reasons: tuple[str, ...]):
        return ReconciliationDecisionV2(
            status=status,
            transaction_id=transaction_id, tray_id=tray_id, operator_id=operator_id,
            observed_borrowed=(), observed_returned=(), pre_open_discrepancies=(),
            undeclared_swaps=(), hazard_pockets=(),
            fod_count=1 if vision_fod_detected else 0, review_pockets=(),
            door_close_allowed=True, carousel_rotation_allowed=carousel_ok,
            ledger_committed=commit, reasons=reasons,
            elapsed_ms=(perf_counter() - started) * 1000.0,
        )

    if vision_fod_detected:
        return build(ReconciliationStatus.FOD_DETECTED, False, False, ("VISION_FOD_DETECTED",))

    before_n, err_b = _snap_load_cell_count(before_reading, "BEFORE")
    after_n, err_a = _snap_load_cell_count(after_reading, "AFTER")
    if err_b or err_a:
        errs = tuple(e for e in (err_b, err_a) if e)
        return build(ReconciliationStatus.REVIEW_REQUIRED, False, False, errs)

    if vision_sku_verified is None:
        return build(ReconciliationStatus.REVIEW_REQUIRED, False, False, ("SKU_VERIFICATION_INCONCLUSIVE",))
    if vision_sku_verified is False:
        return build(ReconciliationStatus.QUANTITY_MISMATCH, True, False, ("SKU_MISMATCH",))

    observed_delta = after_n - before_n
    if observed_delta != requested_delta:
        return build(
            ReconciliationStatus.QUANTITY_MISMATCH, True, False,
            (f"OBSERVED_DELTA:{observed_delta}", f"REQUESTED_DELTA:{requested_delta}"),
        )
    return build(
        ReconciliationStatus.PASS, True, True,
        (f"BEFORE_COUNT:{before_n}", f"AFTER_COUNT:{after_n}", f"DELTA:{observed_delta}"),
    )
