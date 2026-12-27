"""Tests for the pure inventory decision model."""

from src.core.inventory_model import (
    DecisionStatus,
    InventoryDecisionEngine,
    Operation,
    SlotObservation,
    ObservedSlotState,
)


def test_slot_tray_accepts_complete_valid_layout():
    decision = InventoryDecisionEngine().assess_slot_tray(
        [
            SlotObservation(1, ObservedSlotState.OCCUPIED),
            SlotObservation(2, ObservedSlotState.VACANT),
            SlotObservation(3, ObservedSlotState.OCCUPIED),
        ],
        slot_count=3,
        image_usable=True,
    )

    assert decision.status == DecisionStatus.PASS
    assert decision.observed_quantity == 2
    assert decision.rotation_safe is True


def test_slot_tray_refuses_incomplete_observations():
    decision = InventoryDecisionEngine().assess_slot_tray(
        [SlotObservation(1, ObservedSlotState.OCCUPIED)],
        slot_count=2,
        image_usable=True,
    )

    assert decision.status == DecisionStatus.REVIEW_REQUIRED
    assert decision.rotation_safe is False


def test_slot_tray_prioritizes_mechanical_hazard():
    decision = InventoryDecisionEngine().assess_slot_tray(
        [
            SlotObservation(1, ObservedSlotState.TILTED_MISALIGNED),
            SlotObservation(2, ObservedSlotState.UNKNOWN_OBJECT),
        ],
        slot_count=2,
        image_usable=True,
    )

    assert decision.status == DecisionStatus.MECHANICAL_HAZARD
    assert decision.rotation_safe is False


def test_slot_tray_requires_review_for_an_inconclusive_slot():
    decision = InventoryDecisionEngine().assess_slot_tray(
        [
            SlotObservation(1, ObservedSlotState.OCCUPIED),
            SlotObservation(2, ObservedSlotState.REVIEW_REQUIRED),
        ],
        slot_count=2,
        image_usable=True,
    )

    assert decision.status == DecisionStatus.REVIEW_REQUIRED
    assert decision.rotation_safe is False


def test_bulk_borrow_requires_exact_delta_and_verified_sku():
    engine = InventoryDecisionEngine()
    accepted = engine.assess_bulk_transaction(
        before_count=8,
        after_count=6,
        requested_quantity=2,
        operation=Operation.BORROW,
        image_usable=True,
        sku_verified=True,
    )
    rejected = engine.assess_bulk_transaction(
        before_count=8,
        after_count=5,
        requested_quantity=2,
        operation=Operation.BORROW,
        image_usable=True,
        sku_verified=True,
    )

    assert accepted.status == DecisionStatus.PASS
    assert rejected.status == DecisionStatus.MANAGEMENT_MISMATCH


def test_bulk_return_rejects_unverified_sku_before_counting():
    decision = InventoryDecisionEngine().assess_bulk_transaction(
        before_count=3,
        after_count=4,
        requested_quantity=1,
        operation=Operation.RETURN,
        image_usable=True,
        sku_verified=False,
    )

    assert decision.status == DecisionStatus.MANAGEMENT_MISMATCH
    assert decision.reasons == ("sku_mismatch",)
