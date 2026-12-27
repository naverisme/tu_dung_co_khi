"""Physical-First V2 deterministic quantity control core (isolated from legacy/SW5)."""

from .app import create_v2_app
from .camera_capture import (
    CameraCaptureConfig,
    CapturedFrame,
    GpioLedController,
    LockedCameraCapturer,
    NoOpLedController,
    OpenCvV4L2Backend,
    SyntheticCameraBackend,
)
from .change_detector import compare_before_after_pockets
from .geometry import detect_and_rectify_fiducial, rectify_explicit_corners, render_fiducial_tray_canvas
from .ledger import CustodyLedgerV2
from .material_verifier import DeterministicTexturePatchBackend, MaterialVerifierV2, OnnxEmbeddingBackend
from .plc_bridge import (
    InMemoryPlcTransport,
    PlcInterlockBridge,
    PlcPublishReport,
    PyModbusPlcTransport,
)
from .pocket_evaluator import build_pocket_mask_cache, build_tray_profile_v2, inspect_tray_v2
from .profile_store import (
    list_saved_profiles_v2,
    load_tray_profile_v2,
    save_tray_profile_v2,
    validate_tray_id,
)
from .reconciliation import reconcile_bulk_load_cell_transaction, reconcile_slot_transaction
from .service import QuantityControlServiceV2
from .simulator import HeadlessPiSimulatorV2, get_host_telemetry
from .types import (
    CameraCalibration,
    FiducialSpec,
    FodDetection,
    LoadCellReading,
    MaterialReference,
    MaterialVerificationResult,
    PocketCalibration,
    PocketMaskCache,
    PocketMeasurement,
    PocketSpec,
    PocketState,
    ReconciliationDecisionV2,
    ReconciliationStatus,
    RectificationResult,
    StaticPocketDiff,
    StorageMode,
    TransactionRequestV2,
    TrayInspectionV2,
    TrayProfileV2,
)

__all__ = [
    "CameraCalibration",
    "CameraCaptureConfig",
    "CapturedFrame",
    "CustodyLedgerV2",
    "DeterministicTexturePatchBackend",
    "FiducialSpec",
    "FodDetection",
    "GpioLedController",
    "HeadlessPiSimulatorV2",
    "InMemoryPlcTransport",
    "LoadCellReading",
    "LockedCameraCapturer",
    "MaterialReference",
    "MaterialVerificationResult",
    "MaterialVerifierV2",
    "NoOpLedController",
    "OnnxEmbeddingBackend",
    "OpenCvV4L2Backend",
    "PlcInterlockBridge",
    "PlcPublishReport",
    "PocketCalibration",
    "PocketMaskCache",
    "PocketMeasurement",
    "PocketSpec",
    "PocketState",
    "PyModbusPlcTransport",
    "QuantityControlServiceV2",
    "ReconciliationDecisionV2",
    "ReconciliationStatus",
    "RectificationResult",
    "StaticPocketDiff",
    "StorageMode",
    "SyntheticCameraBackend",
    "TransactionRequestV2",
    "TrayInspectionV2",
    "TrayProfileV2",
    "build_pocket_mask_cache",
    "build_tray_profile_v2",
    "compare_before_after_pockets",
    "create_v2_app",
    "detect_and_rectify_fiducial",
    "get_host_telemetry",
    "inspect_tray_v2",
    "list_saved_profiles_v2",
    "load_tray_profile_v2",
    "reconcile_bulk_load_cell_transaction",
    "reconcile_slot_transaction",
    "rectify_explicit_corners",
    "render_fiducial_tray_canvas",
    "save_tray_profile_v2",
    "validate_tray_id",
]
