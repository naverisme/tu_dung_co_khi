"""Kiem thu hop dong fail-closed cua module thi giac khuon mat (kenh phu tuy chon)."""

import numpy as np

from src.tang_2_logic_va_thi_giac.thi_giac_khuon_mat.adapter import (
    DisabledFaceVerifier,
    FaceVerificationResult,
)


def test_disabled_face_verifier_fails_closed():
    verifier = DisabledFaceVerifier()
    dummy_frame = np.zeros((120, 160, 3), dtype=np.uint8)
    result = verifier.verify(dummy_frame)
    assert isinstance(result, FaceVerificationResult)
    assert result.verified is False
    assert result.user_id is None
    assert result.confidence == 0.0
    assert result.reason == "FACE_AUTH_DISABLED_USE_RFID_PIN"
