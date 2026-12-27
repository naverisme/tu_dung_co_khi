"""Kiem thu khoa phoi sang/can bang trang va bo dem camera."""

import numpy as np
import pytest

from src.tang_1_phan_cung.camera.camera_capture import (
    CameraCaptureConfig,
    LockedCameraCapturer,
    NoOpLedController,
    SyntheticCameraBackend,
)


def test_locked_camera_flushes_stale_frames_and_medians_burst():
    stale = [np.zeros((60, 80, 3), dtype=np.uint8) for _ in range(3)]
    clean = np.full((60, 80, 3), 120, dtype=np.uint8)
    impulse = clean.copy()
    impulse[10:20, 10:20] = 255
    backend = SyntheticCameraBackend(stale + [clean, impulse, clean])
    led = NoOpLedController()
    cfg = CameraCaptureConfig("cam_top", flush_frames=3, burst_frames=3, led_settle_ms=0)
    captured = LockedCameraCapturer(cfg, backend=backend, led=led, sleep_fn=lambda _: None).capture()

    assert led.history == [True, False]
    assert captured.burst_count == 3
    assert len(captured.sha256) == 64
    assert np.all(captured.image_bgr == 120)


def test_locked_camera_rejects_unlocked_ae_or_awb_fail_closed():
    frame = np.full((60, 80, 3), 90, dtype=np.uint8)
    backend = SyntheticCameraBackend(
        [frame] * 6,
        controls_locked={
            "auto_exposure_off": False,
            "auto_wb_off": True,
            "auto_focus_off": True,
            "gain_locked": True,
        },
    )
    led = NoOpLedController()
    cfg = CameraCaptureConfig("cam_top", flush_frames=1, burst_frames=1, led_settle_ms=0, require_locked_controls=True)
    with pytest.raises(RuntimeError, match="CAMERA_CONTROLS_NOT_LOCKED"):
        LockedCameraCapturer(cfg, backend=backend, led=led, sleep_fn=lambda _: None).capture()
    assert led.history == [True, False]
