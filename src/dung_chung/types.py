"""Immutable data contracts for the Physical-First V2 quantity control core."""

from dataclasses import dataclass, field
from enum import Enum

import numpy as np


class StorageMode(str, Enum):
    SLOT_TRAY = "SLOT_TRAY"
    BULK_BIN = "BULK_BIN"


class PocketState(str, Enum):
    VACANT = "VACANT"
    OCCUPIED = "OCCUPIED"
    MISALIGNED_HAZARD = "MISALIGNED_HAZARD"
    WRONG_TOOL_OR_SIZE = "WRONG_TOOL_OR_SIZE"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class ReconciliationStatus(str, Enum):
    PASS = "PASS"
    PRE_OPEN_DISCREPANCY = "PRE_OPEN_DISCREPANCY"
    QUANTITY_MISMATCH = "QUANTITY_MISMATCH"
    UNDECLARED_SWAP_DETECTED = "UNDECLARED_SWAP_DETECTED"
    MATERIAL_SPOOF_SUSPECTED = "MATERIAL_SPOOF_SUSPECTED"
    MECHANICAL_HAZARD = "MECHANICAL_HAZARD"
    FOD_DETECTED = "FOD_DETECTED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    LEDGER_ERROR = "LEDGER_ERROR"


@dataclass(frozen=True)
class CameraCalibration:
    camera_matrix: np.ndarray
    dist_coeffs: np.ndarray
    image_size_wh: tuple[int, int]


@dataclass(frozen=True)
class FiducialSpec:
    tray_id: str
    tag_ids_tl_tr_br_bl: tuple[int, int, int, int]
    tray_width_mm: float
    tray_height_mm: float
    dictionary_name: str = "DICT_APRILTAG_36h11"
    tag_margin_mm: float = 12.0


@dataclass(frozen=True)
class RectificationResult:
    rectified_bgr: np.ndarray
    corners_raw_tl_tr_br_bl: np.ndarray
    homography_3x3: np.ndarray
    px_per_mm: float
    localization_method: str
    decoded_tag_ids: tuple[int, ...]
    reprojection_error_px: float
    elapsed_ms: float


@dataclass(frozen=True)
class PocketSpec:
    pocket_id: str
    polygon_px: tuple[tuple[int, int], ...]
    tool_sku: str | None = None
    required: bool = True


@dataclass(frozen=True)
class PocketMaskCache:
    pocket_id: str
    roi_xywh: tuple[int, int, int, int]
    pocket_roi: np.ndarray
    core_roi: np.ndarray
    ring_roi: np.ndarray
    outside_dist_mm_roi: np.ndarray


@dataclass(frozen=True)
class MaterialReference:
    pocket_id: str
    backend_name: str
    global_prototypes: tuple[tuple[float, ...], ...]
    patch_prototypes: tuple[tuple[tuple[float, ...], ...], ...]
    min_intra_cosine: float


@dataclass(frozen=True)
class MaterialVerificationResult:
    pocket_id: str
    passed: bool
    global_cosine: float
    bad_patch_fraction: float
    backend_name: str
    elapsed_ms: float
    reasons: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class PocketCalibration:
    pocket_id: str
    empty_noise_coverage_p99: float
    empty_largest_cc_p99: float
    occupied_coverage_mean: float
    occupied_coverage_min: float
    occupied_coverage_max: float
    occupied_length_mm: float
    occupied_width_mm: float
    occupied_angle_deg: float
    occupied_axis_stability: float
    occupied_hog_signature: tuple[float, ...]
    occupied_profile_x: tuple[float, ...]
    occupied_profile_y: tuple[float, ...]
    empty_frame_count: int
    occupied_frame_count: int


@dataclass(frozen=True)
class TrayProfileV2:
    tray_id: str
    storage_mode: StorageMode
    rectified_size_wh: tuple[int, int]
    px_per_mm: float
    baseline_bgr: np.ndarray
    noise_threshold_lab: np.ndarray
    stable_bg_mask: np.ndarray
    pockets: dict[str, PocketSpec]
    calibrations: dict[str, PocketCalibration]
    fiducial_spec: FiducialSpec | None = None
    camera_calibration: CameraCalibration | None = None
    calibration_status: str = "EXPERIMENTAL_LOW_SAMPLE"
    baseline_lab_f32: np.ndarray | None = None
    baseline_grad_f32: np.ndarray | None = None
    mask_caches: dict[str, PocketMaskCache] = field(default_factory=dict)
    material_references: dict[str, MaterialReference] = field(default_factory=dict)


@dataclass(frozen=True)
class PocketMeasurement:
    pocket_id: str
    state: PocketState
    core_coverage: float
    ring_coverage: float
    largest_cc_area_px: int
    length_mm: float
    width_mm: float
    angle_deg: float
    angle_delta_deg: float
    hog_cosine_sim: float
    profile_l1_dist: float
    outside_max_dist_mm: float
    reasons: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class FodDetection:
    bbox_xywh: tuple[int, int, int, int]
    area_px: int
    area_mm2: float
    centroid_xy: tuple[float, float]


@dataclass(frozen=True)
class TrayInspectionV2:
    tray_id: str
    localization_method: str
    quality_ok: bool
    quality_reasons: tuple[str, ...]
    pockets: dict[str, PocketMeasurement]
    fod_detections: tuple[FodDetection, ...]
    occupied_pocket_ids: tuple[str, ...]
    vacant_pocket_ids: tuple[str, ...]
    elapsed_ms: float
    stage_ms: dict[str, float]
    calibration_status: str


@dataclass(frozen=True)
class StaticPocketDiff:
    pocket_id: str
    lab_p90_delta: float
    grad_l1_delta: float
    changed_ratio: float
    suspected_swap: bool


@dataclass(frozen=True)
class LoadCellReading:
    weight_grams: float
    tare_grams: float
    unit_weight_grams: float
    tolerance_fraction: float = 0.25
    timestamp_iso: str = ""


@dataclass(frozen=True)
class TransactionRequestV2:
    transaction_id: str
    tray_id: str
    operator_id: str
    borrow_pockets: tuple[str, ...] = ()
    return_pockets: tuple[str, ...] = ()
    mode: str = "DECLARED"
    operator_authenticated: bool = False


@dataclass(frozen=True)
class ReconciliationDecisionV2:
    status: ReconciliationStatus
    transaction_id: str
    tray_id: str
    operator_id: str
    observed_borrowed: tuple[str, ...]
    observed_returned: tuple[str, ...]
    pre_open_discrepancies: tuple[str, ...]
    undeclared_swaps: tuple[str, ...]
    hazard_pockets: tuple[str, ...]
    fod_count: int
    review_pockets: tuple[str, ...]
    door_close_allowed: bool
    carousel_rotation_allowed: bool
    ledger_committed: bool
    reasons: tuple[str, ...]
    elapsed_ms: float
    spoof_pockets: tuple[str, ...] = ()
