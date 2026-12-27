"""Image-to-observation algorithms for the inventory core.

The module accepts in-memory, rectified BGR frames only.  It does not know
where frames originate, where profiles are stored, or what consumes its output.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable, Optional, Sequence, Tuple

import cv2
import numpy as np

from src.core.inventory_model import ObservedSlotState, SlotObservation


@dataclass(frozen=True)
class ImageQualityPolicy:
    min_width: int = 160
    min_height: int = 120
    min_laplacian_variance: float = 35.0
    max_dark_ratio: float = 0.35
    max_bright_ratio: float = 0.35


@dataclass(frozen=True)
class ImageQualityAssessment:
    usable: bool
    laplacian_variance: float
    dark_ratio: float
    bright_ratio: float
    reasons: Tuple[str, ...] = field(default_factory=tuple)


class ImageQualityGate:
    """Rejects frames that cannot support a reliable inventory decision."""

    def __init__(self, policy: ImageQualityPolicy = ImageQualityPolicy()):
        self.policy = policy

    def assess(self, frame_bgr: np.ndarray) -> ImageQualityAssessment:
        if frame_bgr is None or frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3:
            return ImageQualityAssessment(False, 0.0, 1.0, 1.0, ("invalid_frame",))

        height, width = frame_bgr.shape[:2]
        if width < self.policy.min_width or height < self.policy.min_height:
            return ImageQualityAssessment(False, 0.0, 1.0, 1.0, ("resolution_too_small",))

        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        dark_ratio = float(np.mean(gray <= 20))
        bright_ratio = float(np.mean(gray >= 245))
        reasons = []
        if blur < self.policy.min_laplacian_variance:
            reasons.append("blurred")
        if dark_ratio > self.policy.max_dark_ratio:
            reasons.append("underexposed")
        if bright_ratio > self.policy.max_bright_ratio:
            reasons.append("overexposed")
        return ImageQualityAssessment(
            usable=not reasons,
            laplacian_variance=round(blur, 3),
            dark_ratio=round(dark_ratio, 4),
            bright_ratio=round(bright_ratio, 4),
            reasons=tuple(reasons),
        )


@dataclass(frozen=True)
class SlotGeometry:
    """Geometry in rectified-frame pixels, supplied by calibration/profile setup."""

    slot_index: int
    slot_polygon: Tuple[Tuple[int, int], ...]
    allowed_polygon: Tuple[Tuple[int, int], ...]
    expected_angle_deg: Optional[float] = None
    expected_length_px: Optional[float] = None
    expected_width_px: Optional[float] = None


@dataclass(frozen=True)
class PlacementPolicy:
    foreground_delta_lab: float = 24.0
    min_component_area_px: int = 80
    min_presence_area_ratio: float = 0.015
    min_containment_ratio: float = 0.95
    max_spillover_ratio: float = 0.05
    max_angle_deviation_deg: float = 12.0
    max_relative_size_error: float = 0.15


@dataclass(frozen=True)
class VisualSlotMetrics:
    slot_index: int
    state: ObservedSlotState
    foreground_area_px: int
    presence_area_ratio: float
    containment_ratio: float
    spillover_ratio: float
    angle_deviation_deg: Optional[float]
    length_px: Optional[float]
    width_px: Optional[float]
    foreground_mask: np.ndarray = field(repr=False, compare=False)
    object_contour: Optional[Tuple[Tuple[int, int], ...]] = None
    reasons: Tuple[str, ...] = field(default_factory=tuple)

    def to_observation(self) -> SlotObservation:
        return SlotObservation(self.slot_index, self.state)


@dataclass(frozen=True)
class ForegroundExtraction:
    """Visible object evidence obtained by subtracting an empty baseline."""

    mask: np.ndarray = field(repr=False, compare=False)
    contours: Tuple[Tuple[Tuple[int, int], ...], ...] = field(default_factory=tuple)
    foreground_ratio: float = 0.0
    usable: bool = False
    reasons: Tuple[str, ...] = field(default_factory=tuple)


class BaselineObjectExtractor:
    """Extracts visible object outlines before any pocket-specific decision."""

    def __init__(self, delta_lab: float = 24.0, min_component_area_px: int = 100):
        self.delta_lab = delta_lab
        self.min_component_area_px = min_component_area_px

    def extract(self, current_bgr: np.ndarray, reference_bgr: np.ndarray) -> ForegroundExtraction:
        if current_bgr is None or reference_bgr is None or current_bgr.shape != reference_bgr.shape:
            raise ValueError("Current and baseline images must have identical rectified shapes.")
        height, width = current_bgr.shape[:2]
        roi = np.zeros((height, width), dtype=np.uint8)
        margin_x, margin_y = max(8, width // 25), max(8, height // 25)
        roi[margin_y:height - margin_y, margin_x:width - margin_x] = 255
        current_lab = cv2.cvtColor(current_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
        reference_lab = cv2.cvtColor(reference_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
        # Correct a frame-wide brightness/colour shift with robust channel medians.
        for channel in range(3):
            shift = np.median(reference_lab[:, :, channel][roi > 0] - current_lab[:, :, channel][roi > 0])
            current_lab[:, :, channel] += shift
        delta = np.linalg.norm(current_lab - reference_lab, axis=2)
        raw = ((delta >= self.delta_lab) & (roi > 0)).astype(np.uint8) * 255
        raw = cv2.morphologyEx(raw, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        cleaned = cv2.morphologyEx(raw, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        components, labels, stats, _ = cv2.connectedComponentsWithStats(cleaned)
        mask = np.zeros_like(cleaned)
        for label in range(1, components):
            if stats[label, cv2.CC_STAT_AREA] >= self.min_component_area_px:
                mask[labels == label] = 255
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        serialized = tuple(tuple((int(point[0][0]), int(point[0][1])) for point in contour) for contour in contours)
        ratio = float(np.count_nonzero(mask)) / max(1, int(np.count_nonzero(roi)))
        reasons = []
        if ratio > 0.35:
            reasons.append("foreground_covers_too_much_of_tray")
        if not serialized:
            reasons.append("no_visible_object_boundary")
        return ForegroundExtraction(mask, serialized, round(ratio, 4), not reasons, tuple(reasons))


class SlotPlacementInspector:
    """Compares a rectified frame with a calibrated empty-tray reference."""

    def __init__(self, policy: PlacementPolicy = PlacementPolicy()):
        self.policy = policy

    def inspect(
        self,
        current_bgr: np.ndarray,
        empty_reference_bgr: np.ndarray,
        geometry: SlotGeometry,
    ) -> VisualSlotMetrics:
        self._validate_frames(current_bgr, empty_reference_bgr)
        slot_mask = self._polygon_mask(current_bgr.shape[:2], geometry.slot_polygon)
        allowed_mask = self._polygon_mask(current_bgr.shape[:2], geometry.allowed_polygon)
        foreground = self._foreground_mask(current_bgr, empty_reference_bgr, slot_mask)

        slot_area = int(np.count_nonzero(slot_mask))
        foreground_area = int(np.count_nonzero(foreground))
        presence_ratio = foreground_area / max(1, slot_area)
        if presence_ratio < self.policy.min_presence_area_ratio:
            return VisualSlotMetrics(
                geometry.slot_index, ObservedSlotState.VACANT, foreground_area,
                round(presence_ratio, 4), 1.0, 0.0, None, None, None, foreground, None,
            )

        inside = int(np.count_nonzero(cv2.bitwise_and(foreground, allowed_mask)))
        containment = inside / max(1, foreground_area)
        spillover = 1.0 - containment
        contour = self._largest_contour(foreground)
        angle, length, width = self._shape_metrics(contour)
        reasons = []
        if containment < self.policy.min_containment_ratio:
            reasons.append("outside_allowed_region")
        if spillover > self.policy.max_spillover_ratio:
            reasons.append("spillover")

        deviation = None
        if angle is not None and geometry.expected_angle_deg is not None:
            deviation = self._angle_distance(angle, geometry.expected_angle_deg)
            if deviation > self.policy.max_angle_deviation_deg:
                reasons.append("angle_deviation")
        if not self._size_matches(length, geometry.expected_length_px):
            reasons.append("length_mismatch")
        if not self._size_matches(width, geometry.expected_width_px):
            reasons.append("width_mismatch")

        if "spillover" in reasons or "angle_deviation" in reasons:
            state = ObservedSlotState.TILTED_MISALIGNED
        elif "outside_allowed_region" in reasons or "length_mismatch" in reasons or "width_mismatch" in reasons:
            state = ObservedSlotState.WRONG_SLOT_SIZE
        else:
            state = ObservedSlotState.OCCUPIED
        object_contour = tuple((int(point[0][0]), int(point[0][1])) for point in contour) if contour is not None else None
        return VisualSlotMetrics(
            geometry.slot_index, state, foreground_area, round(presence_ratio, 4),
            round(containment, 4), round(spillover, 4),
            round(deviation, 3) if deviation is not None else None,
            round(length, 3) if length is not None else None,
            round(width, 3) if width is not None else None,
            foreground, object_contour, tuple(reasons),
        )

    def _foreground_mask(self, current: np.ndarray, reference: np.ndarray, slot_mask: np.ndarray) -> np.ndarray:
        current_lab = cv2.cvtColor(current, cv2.COLOR_BGR2LAB).astype(np.float32)
        reference_lab = cv2.cvtColor(reference, cv2.COLOR_BGR2LAB).astype(np.float32)
        delta = np.linalg.norm(current_lab - reference_lab, axis=2)
        raw = ((delta >= self.policy.foreground_delta_lab) & (slot_mask > 0)).astype(np.uint8) * 255
        cleaned = cv2.morphologyEx(raw, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        components, labels, stats, _ = cv2.connectedComponentsWithStats(cleaned)
        kept = np.zeros_like(cleaned)
        for label in range(1, components):
            if stats[label, cv2.CC_STAT_AREA] >= self.policy.min_component_area_px:
                kept[labels == label] = 255
        return kept

    @staticmethod
    def _polygon_mask(shape: Tuple[int, int], polygon: Sequence[Tuple[int, int]]) -> np.ndarray:
        if len(polygon) < 3:
            raise ValueError("Slot polygons require at least three points.")
        mask = np.zeros(shape, dtype=np.uint8)
        cv2.fillPoly(mask, [np.asarray(polygon, dtype=np.int32)], 255)
        return mask

    @staticmethod
    def _largest_contour(mask: np.ndarray) -> Optional[np.ndarray]:
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        return max(contours, key=cv2.contourArea) if contours else None

    @staticmethod
    def _shape_metrics(contour: Optional[np.ndarray]) -> Tuple[Optional[float], Optional[float], Optional[float]]:
        if contour is None or len(contour) < 3:
            return None, None, None
        (_, _), (side_a, side_b), angle = cv2.minAreaRect(contour)
        length, width = sorted((float(side_a), float(side_b)), reverse=True)
        if side_a < side_b:
            angle += 90.0
        return angle % 180.0, length, width

    def _size_matches(self, measured: Optional[float], expected: Optional[float]) -> bool:
        if measured is None or expected is None or expected <= 0:
            return True
        return abs(measured - expected) / expected <= self.policy.max_relative_size_error

    @staticmethod
    def _angle_distance(actual: float, expected: float) -> float:
        return abs((actual - expected + 90.0) % 180.0 - 90.0)

    @staticmethod
    def _validate_frames(current: np.ndarray, reference: np.ndarray) -> None:
        if current is None or reference is None or current.shape != reference.shape:
            raise ValueError("Current and empty-reference frames must have identical shapes.")
        if current.ndim != 3 or current.shape[2] != 3:
            raise ValueError("Frames must be BGR images with three channels.")


def derive_inner_rim_contours_from_colored_floor(
    cavity_mask: np.ndarray,
    slot_regions: Sequence[Tuple[int, int, int, int]],
) -> Tuple[Optional[Tuple[Tuple[int, int], ...]], ...]:
    """Extract the observable inner pocket rim from the coloured floor boundary.

    The outer contour of the segmented floor is the inner edge of the
    surrounding pocket wall. It supports seating checks after inward erosion;
    it does not model wall thickness or the outer material edge.
    """
    if cavity_mask is None or cavity_mask.ndim != 2:
        raise ValueError("Cavity mask must be a single-channel image.")
    geometries = []
    for index, (x1, y1, x2, y2) in enumerate(slot_regions, start=1):
        region = cavity_mask[y1:y2, x1:x2]
        contours, _ = cv2.findContours(region, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        minimum_area = max(80.0, float(region.size) * 0.02)
        candidates = [contour for contour in contours if cv2.contourArea(contour) >= minimum_area]
        if not candidates:
            geometries.append(None)
            continue
        contour = max(candidates, key=cv2.contourArea)
        floor_points = tuple((int(point[0][0] + x1), int(point[0][1] + y1)) for point in contour)
        geometries.append(floor_points)
    return tuple(geometries)


derive_floor_contours_from_reference = derive_inner_rim_contours_from_colored_floor


def slot_geometry_from_rim(
    slot_index: int,
    rim_polygon: Sequence[Tuple[int, int]],
    frame_shape: Tuple[int, int],
    *,
    clearance_px: int = 7,
) -> SlotGeometry:
    """Build inspectable geometry from a manually confirmed mechanical rim.

    The permitted seating area is an erosion of the rim, so a tool that reaches
    the physical wall is still reported as a placement risk.  A colour/floor
    mask is deliberately not accepted here.
    """
    if len(rim_polygon) < 3:
        raise ValueError("A pocket rim needs at least three points.")
    height, width = frame_shape[:2]
    rim = tuple((int(x), int(y)) for x, y in rim_polygon)
    rim_mask = np.zeros((height, width), dtype=np.uint8)
    cv2.fillPoly(rim_mask, [np.asarray(rim, dtype=np.int32)], 255)
    if not np.any(rim_mask):
        raise ValueError("Pocket rim lies outside the rectified frame.")
    kernel_size = max(1, int(clearance_px) * 2 + 1)
    allowed_mask = cv2.erode(rim_mask, np.ones((kernel_size, kernel_size), np.uint8))
    contours, _ = cv2.findContours(allowed_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        raise ValueError("Pocket rim is too small for the configured safety clearance.")
    allowed = max(contours, key=cv2.contourArea)
    allowed_points = tuple((int(point[0][0]), int(point[0][1])) for point in allowed)
    return SlotGeometry(slot_index=slot_index, slot_polygon=rim, allowed_polygon=allowed_points)


class IdentityStatus(str, Enum):
    MATCH = "MATCH"
    MISMATCH = "MISMATCH"
    INCONCLUSIVE = "INCONCLUSIVE"


@dataclass(frozen=True)
class IdentityReference:
    sku: str
    embedding: np.ndarray
    length_px: Optional[float] = None
    width_px: Optional[float] = None


@dataclass(frozen=True)
class IdentityPolicy:
    min_embedding_similarity: float
    min_geometry_similarity: float
    min_combined_similarity: float
    embedding_weight: float = 0.25
    geometry_weight: float = 0.75
    max_relative_geometry_error: float = 0.15


@dataclass(frozen=True)
class IdentityAssessment:
    status: IdentityStatus
    matched_sku: Optional[str]
    embedding_similarity: float
    geometry_similarity: float
    combined_similarity: float
    reasons: Tuple[str, ...] = field(default_factory=tuple)


class ExemplarIdentityVerifier:
    """Matches a candidate embedding and measured shape with registered exemplars."""

    def __init__(self, policy: IdentityPolicy):
        if abs(policy.embedding_weight + policy.geometry_weight - 1.0) > 1e-6:
            raise ValueError("Identity weights must sum to one.")
        self.policy = policy

    def assess(
        self,
        candidate_embedding: Optional[np.ndarray],
        *,
        length_px: Optional[float],
        width_px: Optional[float],
        references: Iterable[IdentityReference],
        allowed_skus: Iterable[str],
    ) -> IdentityAssessment:
        if candidate_embedding is None or np.linalg.norm(candidate_embedding) < 1e-6:
            return IdentityAssessment(IdentityStatus.INCONCLUSIVE, None, 0.0, 0.0, 0.0, ("missing_embedding",))
        refs = tuple(references)
        if not refs:
            return IdentityAssessment(IdentityStatus.INCONCLUSIVE, None, 0.0, 0.0, 0.0, ("no_references",))

        best = None
        for reference in refs:
            embedding_score = self._cosine(candidate_embedding, reference.embedding)
            geometry_score = self._geometry_similarity(length_px, width_px, reference)
            combined = self.policy.embedding_weight * embedding_score + self.policy.geometry_weight * geometry_score
            candidate = (combined, embedding_score, geometry_score, reference)
            if best is None or candidate[0] > best[0]:
                best = candidate

        combined, embedding_score, geometry_score, reference = best
        meets_threshold = (
            embedding_score >= self.policy.min_embedding_similarity
            and geometry_score >= self.policy.min_geometry_similarity
            and combined >= self.policy.min_combined_similarity
        )
        if not meets_threshold:
            return IdentityAssessment(IdentityStatus.INCONCLUSIVE, None, embedding_score, geometry_score, combined, ("below_calibrated_threshold",))
        if reference.sku not in set(allowed_skus):
            return IdentityAssessment(IdentityStatus.MISMATCH, reference.sku, embedding_score, geometry_score, combined, ("sku_not_allowed_in_slot",))
        return IdentityAssessment(IdentityStatus.MATCH, reference.sku, embedding_score, geometry_score, combined)

    @staticmethod
    def _cosine(left: np.ndarray, right: np.ndarray) -> float:
        left = np.asarray(left, dtype=np.float32).flatten()
        right = np.asarray(right, dtype=np.float32).flatten()
        if left.shape != right.shape:
            return 0.0
        denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
        return 0.0 if denominator < 1e-6 else float(np.clip(np.dot(left, right) / denominator, -1.0, 1.0))

    def _geometry_similarity(self, length: Optional[float], width: Optional[float], reference: IdentityReference) -> float:
        scores = []
        for measured, expected in ((length, reference.length_px), (width, reference.width_px)):
            if measured is not None and expected is not None and expected > 0:
                error = abs(measured - expected) / expected
                scores.append(max(0.0, 1.0 - error / self.policy.max_relative_geometry_error))
        return float(np.mean(scores)) if scores else 0.0


def to_slot_observation(
    visual: VisualSlotMetrics,
    identity: Optional[IdentityAssessment] = None,
) -> SlotObservation:
    """Combine placement and identity gates into one decision-engine input.

    Placement errors always remain placement errors.  An occupied, well-seated
    object needs a conclusive identity match before it may become OCCUPIED.
    """
    if visual.state != ObservedSlotState.OCCUPIED:
        return visual.to_observation()
    if identity is None or identity.status == IdentityStatus.INCONCLUSIVE:
        return SlotObservation(visual.slot_index, ObservedSlotState.REVIEW_REQUIRED)
    if identity.status == IdentityStatus.MISMATCH:
        return SlotObservation(visual.slot_index, ObservedSlotState.WRONG_TRAY)
    return SlotObservation(visual.slot_index, ObservedSlotState.OCCUPIED)
