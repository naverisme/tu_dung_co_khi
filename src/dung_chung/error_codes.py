"""Unified system error codes (E100-E599) shared across all 4 architecture layers."""

from enum import Enum


class ErrorCode(str, Enum):
    """Canonical error codes matching docs/software/03-data-and-security/error-codes.md."""

    # E1xx — Vision & Reconciliation
    VISION_DISCREPANCY_OR_SPOOF = "E103"
    MECHANICAL_HAZARD_OR_FOD = "E104"
    REVIEW_REQUIRED = "E105"

    # E2xx — PLC & Hardware
    E_STOP_ACTIVE = "E201"
    LIGHT_CURTAIN_BLOCKED = "E202"
    DOOR_JAM_OR_SENSOR_FAULT = "E203"
    MOTOR_OVERLOAD = "E204"
    PLC_LINK_DOWN = "E205"
    THRU_BEAM_Z_BLOCKED = "E206"
    READBACK_MISMATCH = "E207"

    # E3xx — Security & RBAC
    AUTH_FAILED_OR_LOCKED = "E301"
    REAUTH_REQUIRED = "E302"
    LOCAL_ONLY_VIOLATION = "E303"
    SELF_APPROVAL_DENIED = "E304"

    # E4xx — Session FSM Workflows
    CABINET_BUSY = "E401"
    DOOR_TIMEOUT = "E402"
    POWER_LOSS_MID_SESSION = "E409"

    # E5xx — Storage & 24/7 Ops
    DISK_SPACE_CRITICAL = "E501"
    CHECKSUM_MISMATCH = "E502"
    RTC_TIME_INVALID = "E503"
