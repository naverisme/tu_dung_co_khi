import cv2
import numpy as np

from src.core.inventory_model import ObservedSlotState
from src.core.vision_model import (
    ExemplarIdentityVerifier,
    BaselineObjectExtractor,
    IdentityPolicy,
    IdentityReference,
    IdentityStatus,
    PlacementPolicy,
    SlotGeometry,
    SlotPlacementInspector,
    derive_inner_rim_contours_from_colored_floor,
    slot_geometry_from_rim,
    to_slot_observation,
)


def _empty_frame():
    image = np.zeros((120, 200, 3), dtype=np.uint8)
    cv2.rectangle(image, (5, 5), (194, 114), (35, 35, 35), -1)
    return image


def _geometry():
    return SlotGeometry(
        slot_index=1,
        slot_polygon=((10, 10), (190, 10), (190, 110), (10, 110)),
        allowed_polygon=((30, 20), (170, 20), (170, 100), (30, 100)),
        expected_angle_deg=0.0,
    )


def test_slot_inspector_detects_vacant_slot_against_empty_reference():
    reference = _empty_frame()
    metrics = SlotPlacementInspector().inspect(reference.copy(), reference, _geometry())

    assert metrics.state == ObservedSlotState.VACANT
    assert metrics.foreground_area_px == 0


def test_baseline_extractor_returns_the_visible_object_contour():
    reference = _empty_frame()
    current = reference.copy()
    cv2.rectangle(current, (60, 45), (140, 75), (200, 200, 200), -1)

    extraction = BaselineObjectExtractor().extract(current, reference)

    assert extraction.usable is True
    assert len(extraction.contours) == 1


def test_coloured_floor_boundary_is_the_observable_inner_rim():
    mask = np.zeros((100, 160), dtype=np.uint8)
    cv2.ellipse(mask, (80, 50), (45, 25), 0, 0, 360, 255, -1)

    contour = derive_inner_rim_contours_from_colored_floor(mask, [(10, 10, 150, 90)])[0]

    assert contour is not None
    assert len(contour) > 4


def test_allowed_region_is_eroded_from_confirmed_mechanical_rim():
    geometry = slot_geometry_from_rim(1, ((10, 10), (190, 10), (190, 110), (10, 110)), (120, 200))

    rim_mask = SlotPlacementInspector._polygon_mask((120, 200), geometry.slot_polygon)
    allowed_mask = SlotPlacementInspector._polygon_mask((120, 200), geometry.allowed_polygon)
    assert np.count_nonzero(allowed_mask) < np.count_nonzero(rim_mask)


def test_slot_inspector_accepts_contained_object():
    reference = _empty_frame()
    current = reference.copy()
    cv2.rectangle(current, (60, 45), (140, 75), (200, 200, 200), -1)

    metrics = SlotPlacementInspector(PlacementPolicy(max_angle_deviation_deg=90.0)).inspect(current, reference, _geometry())

    assert metrics.state == ObservedSlotState.OCCUPIED
    assert metrics.containment_ratio == 1.0


def test_slot_inspector_marks_spillover_as_mechanical_hazard():
    reference = _empty_frame()
    current = reference.copy()
    cv2.rectangle(current, (15, 45), (145, 75), (200, 200, 200), -1)

    metrics = SlotPlacementInspector(PlacementPolicy(max_angle_deviation_deg=90.0)).inspect(current, reference, _geometry())

    assert metrics.state == ObservedSlotState.TILTED_MISALIGNED
    assert "spillover" in metrics.reasons


def test_identity_verifier_requires_geometry_and_embedding_match():
    verifier = ExemplarIdentityVerifier(
        IdentityPolicy(
            min_embedding_similarity=0.90,
            min_geometry_similarity=0.80,
            min_combined_similarity=0.85,
        )
    )
    match = verifier.assess(
        np.array([1.0, 0.0], dtype=np.float32),
        length_px=100.0,
        width_px=20.0,
        references=[IdentityReference("CUTTER_10", np.array([1.0, 0.0]), 100.0, 20.0)],
        allowed_skus=["CUTTER_10"],
    )
    mismatch = verifier.assess(
        np.array([1.0, 0.0], dtype=np.float32),
        length_px=100.0,
        width_px=20.0,
        references=[IdentityReference("CUTTER_10", np.array([1.0, 0.0]), 100.0, 20.0)],
        allowed_skus=["CUTTER_12"],
    )

    assert match.status == IdentityStatus.MATCH
    assert mismatch.status == IdentityStatus.MISMATCH


def test_combined_observation_never_accepts_an_inconclusive_identity():
    reference = _empty_frame()
    current = reference.copy()
    cv2.rectangle(current, (60, 45), (140, 75), (200, 200, 200), -1)
    visual = SlotPlacementInspector(PlacementPolicy(max_angle_deviation_deg=90.0)).inspect(current, reference, _geometry())
    inconclusive = ExemplarIdentityVerifier(
        IdentityPolicy(0.90, 0.80, 0.85)
    ).assess(
        np.array([1.0, 0.0], dtype=np.float32),
        length_px=100.0,
        width_px=20.0,
        references=[],
        allowed_skus=["CUTTER_10"],
    )

    observation = to_slot_observation(visual, inconclusive)

    assert observation.state == ObservedSlotState.REVIEW_REQUIRED
