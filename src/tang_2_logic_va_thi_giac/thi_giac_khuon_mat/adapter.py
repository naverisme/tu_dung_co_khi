"""Khung hop dong xac thuc khuon mat (mac dinh TAT — uu tien RFID/QR + PIN)."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class FaceVerificationResult:
    """Ket qua doi chieu khuon mat (chi dung nhu kenh phu, khong thay the RFID/PIN)."""

    verified: bool
    user_id: str | None
    confidence: float
    reason: str


class FaceVerifier(Protocol):
    """Giao dien chung cho backend nhan dien khuon mat khi can bat sau nay."""

    def verify(self, frame_bgr) -> FaceVerificationResult:
        ...


class DisabledFaceVerifier:
    """Bo mac dinh fail-closed khi chua bat xac thuc khuon mat tren Raspberry Pi 4."""

    def verify(self, frame_bgr) -> FaceVerificationResult:
        return FaceVerificationResult(
            verified=False,
            user_id=None,
            confidence=0.0,
            reason="FACE_AUTH_DISABLED_USE_RFID_PIN",
        )
