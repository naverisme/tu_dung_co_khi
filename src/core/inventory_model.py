"""Pure domain model for inventory inspection.

This module deliberately has no camera, database, HTTP, or PLC dependency.
Adapters may translate their inputs into observations, but only this module
decides whether a tray/bin state and a borrow/return transition are valid.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable, Optional, Tuple


class StorageMode(str, Enum):
    """Physical storage contract; the counting rule depends on this choice."""

    SLOT_TRAY = "SLOT_TRAY"  # Exactly zero or one tool in each named slot.
    BULK_BIN = "BULK_BIN"    # Many homogeneous instances of one SKU.


class Operation(str, Enum):
    BORROW = "BORROW"
    RETURN = "RETURN"


class ObservedSlotState(str, Enum):
    VACANT = "VACANT"
    OCCUPIED = "OCCUPIED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    TILTED_MISALIGNED = "TILTED_MISALIGNED"
    WRONG_SLOT_SIZE = "WRONG_SLOT_SIZE"
    WRONG_TRAY = "WRONG_TRAY"
    UNKNOWN_OBJECT = "UNKNOWN_OBJECT"


class DecisionStatus(str, Enum):
    PASS = "PASS"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    MANAGEMENT_MISMATCH = "MANAGEMENT_MISMATCH"
    MECHANICAL_HAZARD = "MECHANICAL_HAZARD"


@dataclass(frozen=True)
class SlotObservation:
    slot_index: int
    state: ObservedSlotState


@dataclass(frozen=True)
class InventoryDecision:
    status: DecisionStatus
    message: str
    observed_quantity: Optional[int] = None
    expected_quantity: Optional[int] = None
    requires_manual_review: bool = False
    rotation_safe: bool = False
    reasons: Tuple[str, ...] = field(default_factory=tuple)


class InventoryDecisionEngine:
    """Deterministic business rules for slot trays and homogeneous bulk bins."""

    def assess_slot_tray(
        self,
        observations: Iterable[SlotObservation],
        *,
        slot_count: int,
        image_usable: bool,
    ) -> InventoryDecision:
        """Assess a one-tool-per-slot tray without interpreting image pixels."""
        if not image_usable:
            return self._review("Image quality is insufficient for a decision.")
        if slot_count <= 0:
            return self._review("Tray configuration has no valid slot count.")

        items = tuple(observations)
        indexes = tuple(item.slot_index for item in items)
        expected_indexes = set(range(1, slot_count + 1))
        if len(items) != slot_count or set(indexes) != expected_indexes or len(set(indexes)) != len(indexes):
            return self._review("Slot observations do not cover the configured tray exactly once.")

        states = tuple(item.state for item in items)
        occupied = sum(state == ObservedSlotState.OCCUPIED for state in states)
        hazards = tuple(
            f"slot:{item.slot_index}:{item.state.value}"
            for item in items
            if item.state == ObservedSlotState.TILTED_MISALIGNED
        )
        if hazards:
            return InventoryDecision(
                DecisionStatus.MECHANICAL_HAZARD,
                "A tool is misaligned and may collide during rotation.",
                observed_quantity=occupied,
                requires_manual_review=True,
                rotation_safe=False,
                reasons=hazards,
            )

        reviews = tuple(
            f"slot:{item.slot_index}:{item.state.value}"
            for item in items
            if item.state == ObservedSlotState.REVIEW_REQUIRED
        )
        if reviews:
            return InventoryDecision(
                DecisionStatus.REVIEW_REQUIRED,
                "At least one slot cannot be decided with sufficient confidence.",
                observed_quantity=occupied,
                requires_manual_review=True,
                rotation_safe=False,
                reasons=reviews,
            )

        mismatches = tuple(
            f"slot:{item.slot_index}:{item.state.value}"
            for item in items
            if item.state in {
                ObservedSlotState.WRONG_SLOT_SIZE,
                ObservedSlotState.WRONG_TRAY,
                ObservedSlotState.UNKNOWN_OBJECT,
            }
        )
        if mismatches:
            return InventoryDecision(
                DecisionStatus.MANAGEMENT_MISMATCH,
                "Tray contents do not match the configured storage contract.",
                observed_quantity=occupied,
                requires_manual_review=True,
                rotation_safe=True,
                reasons=mismatches,
            )

        return InventoryDecision(
            DecisionStatus.PASS,
            "Every slot has a valid occupied or vacant state.",
            observed_quantity=occupied,
            rotation_safe=True,
        )

    def assess_bulk_transaction(
        self,
        *,
        before_count: Optional[int],
        after_count: Optional[int],
        requested_quantity: int,
        operation: Operation,
        image_usable: bool,
        sku_verified: Optional[bool],
    ) -> InventoryDecision:
        """Validate a count delta for a bin containing one homogeneous SKU."""
        if not image_usable:
            return self._review("Image quality is insufficient for a count decision.")
        if sku_verified is None:
            return self._review("SKU verification is inconclusive.")
        if sku_verified is False:
            return InventoryDecision(
                DecisionStatus.MANAGEMENT_MISMATCH,
                "The bin contains an unverified or incorrect SKU.",
                requires_manual_review=True,
                rotation_safe=True,
                reasons=("sku_mismatch",),
            )
        if before_count is None or after_count is None or min(before_count, after_count) < 0:
            return self._review("A non-negative before and after count is required.")
        if requested_quantity <= 0:
            return self._review("Requested quantity must be greater than zero.")

        observed_delta = before_count - after_count
        if operation == Operation.RETURN:
            observed_delta = after_count - before_count
        if observed_delta != requested_quantity:
            return InventoryDecision(
                DecisionStatus.MANAGEMENT_MISMATCH,
                "Observed quantity change does not match the requested transaction.",
                observed_quantity=after_count,
                expected_quantity=requested_quantity,
                requires_manual_review=True,
                rotation_safe=True,
                reasons=(f"observed_delta:{observed_delta}",),
            )

        return InventoryDecision(
            DecisionStatus.PASS,
            "SKU and before/after quantity change are valid.",
            observed_quantity=after_count,
            expected_quantity=requested_quantity,
            rotation_safe=True,
        )

    @staticmethod
    def _review(message: str) -> InventoryDecision:
        return InventoryDecision(
            DecisionStatus.REVIEW_REQUIRED,
            message,
            requires_manual_review=True,
            rotation_safe=False,
        )
