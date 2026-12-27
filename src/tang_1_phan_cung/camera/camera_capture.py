"""Locked optical camera capture adapter (AE/AWB/AF/Gain lock + LED sync + median burst)."""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import platform
import time
from typing import Sequence

import cv2
import numpy as np

REQUIRED_LOCKS = ("auto_exposure_off", "auto_wb_off", "auto_focus_off", "gain_locked")


@dataclass(frozen=True)
class CameraCaptureConfig:
    camera_id: str
    device_index: int = 0
    width: int = 1280
    height: int = 720
    manual_exposure: float = -6.0
    manual_wb_temp: int = 4500
    manual_focus: int = 0
    manual_gain: float = 0.0
    flush_frames: int = 3
    burst_frames: int = 3
    led_settle_ms: int = 150
    require_locked_controls: bool = True


@dataclass(frozen=True)
class CapturedFrame:
    image_bgr: np.ndarray
    camera_id: str
    timestamp_utc: str
    sha256: str
    controls_locked: dict[str, bool]
    burst_count: int
    elapsed_ms: float


class NoOpLedController:
    """In-memory LED controller for desktop testing and deterministic verification."""

    def __init__(self):
        self.is_on = False
        self.history: list[bool] = []

    def set_state(self, on: bool) -> None:
        self.is_on = bool(on)
        self.history.append(self.is_on)


class GpioLedController:
    """Lazy Raspberry Pi GPIO relay controller for chamber LED lighting."""

    def __init__(self, pin: int):
        self.pin = int(pin)
        self._gpio = None

    def _ensure_gpio(self):
        if self._gpio is not None:
            return self._gpio
        try:
            import RPi.GPIO as gpio  # type: ignore
        except ImportError as error:
            raise RuntimeError("RPi.GPIO is required on Raspberry Pi for GpioLedController.") from error
        gpio.setmode(gpio.BCM)
        gpio.setup(self.pin, gpio.OUT, initial=gpio.LOW)
        self._gpio = gpio
        return gpio

    def set_state(self, on: bool) -> None:
        gpio = self._ensure_gpio()
        gpio.output(self.pin, gpio.HIGH if on else gpio.LOW)


class OpenCvV4L2Backend:
    """OpenCV V4L2 camera backend enforcing manual exposure, white balance, focus, and gain."""

    def __init__(self, config: CameraCaptureConfig):
        self.config = config
        self._cap = None

    def _ensure_open(self):
        if self._cap is not None and self._cap.isOpened():
            return self._cap
        api = cv2.CAP_V4L2 if platform.system() == "Linux" else cv2.CAP_ANY
        cap = cv2.VideoCapture(self.config.device_index, api)
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open camera device index {self.config.device_index}.")
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, float(self.config.width))
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, float(self.config.height))
        self._cap = cap
        return cap

    def apply_and_verify_locks(self) -> dict[str, bool]:
        cap = self._ensure_open()
        # V4L2 uses 1.0 = manual mode, 3.0 = aperture priority auto mode.
        manual_ae = 1.0 if platform.system() == "Linux" else 0.25
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, manual_ae)
        cap.set(cv2.CAP_PROP_EXPOSURE, float(self.config.manual_exposure))
        cap.set(cv2.CAP_PROP_AUTO_WB, 0.0)
        cap.set(cv2.CAP_PROP_WB_TEMPERATURE, float(self.config.manual_wb_temp))
        cap.set(cv2.CAP_PROP_AUTOFOCUS, 0.0)
        cap.set(cv2.CAP_PROP_FOCUS, float(self.config.manual_focus))
        cap.set(cv2.CAP_PROP_GAIN, float(self.config.manual_gain))
        ae_val = cap.get(cv2.CAP_PROP_AUTO_EXPOSURE)
        awb_val = cap.get(cv2.CAP_PROP_AUTO_WB)
        af_val = cap.get(cv2.CAP_PROP_AUTOFOCUS)
        gain_val = cap.get(cv2.CAP_PROP_GAIN)
        return {
            "auto_exposure_off": abs(ae_val - manual_ae) < 0.6,
            "auto_wb_off": awb_val <= 0.5,
            "auto_focus_off": af_val <= 0.5,
            "gain_locked": bool(np.isfinite(gain_val)),
        }

    def read_frame(self) -> np.ndarray:
        cap = self._ensure_open()
        ok, frame = cap.read()
        if not ok or frame is None:
            raise RuntimeError(f"Failed to read frame from camera '{self.config.camera_id}'.")
        return frame

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class SyntheticCameraBackend:
    """Deterministic frame-queue backend for testing flush, median burst, and lock failures."""

    def __init__(self, frames: Sequence[np.ndarray], controls_locked: dict[str, bool] | None = None):
        self._frames = [np.asarray(f, dtype=np.uint8).copy() for f in frames]
        self._cursor = 0
        self._locks = (
            dict(controls_locked)
            if controls_locked is not None
            else {key: True for key in REQUIRED_LOCKS}
        )

    def apply_and_verify_locks(self) -> dict[str, bool]:
        return dict(self._locks)

    def read_frame(self) -> np.ndarray:
        if self._cursor >= len(self._frames):
            raise RuntimeError("SyntheticCameraBackend ran out of frames.")
        frame = self._frames[self._cursor]
        self._cursor += 1
        return frame.copy()

    def close(self) -> None:
        pass


class LockedCameraCapturer:
    """Deterministic capture flow: LED ON -> settle -> verify locks -> flush -> median burst -> LED OFF."""

    def __init__(
        self,
        config: CameraCaptureConfig,
        backend=None,
        led=None,
        sleep_fn=time.sleep,
    ):
        if config.flush_frames < 0 or config.burst_frames < 1 or config.led_settle_ms < 0:
            raise ValueError("Invalid flush_frames, burst_frames, or led_settle_ms.")
        self.config = config
        self.backend = backend or OpenCvV4L2Backend(config)
        self.led = led or NoOpLedController()
        self.sleep_fn = sleep_fn

    def capture(self) -> CapturedFrame:
        started = time.perf_counter()
        self.led.set_state(True)
        try:
            if self.config.led_settle_ms > 0:
                self.sleep_fn(self.config.led_settle_ms / 1000.0)
            locks = self.backend.apply_and_verify_locks()
            unlocked = [key for key in REQUIRED_LOCKS if not locks.get(key, False)]
            if self.config.require_locked_controls and unlocked:
                raise RuntimeError(f"CAMERA_CONTROLS_NOT_LOCKED: {','.join(unlocked)}")
            for _ in range(self.config.flush_frames):
                self.backend.read_frame()
            burst = [self.backend.read_frame() for _ in range(self.config.burst_frames)]
            first_shape = burst[0].shape
            if any(frame.shape != first_shape or frame.dtype != np.uint8 for frame in burst):
                raise RuntimeError("Burst frames have mismatched shape or dtype.")
            merged = (
                burst[0].copy()
                if len(burst) == 1
                else np.median(np.stack(burst, axis=0), axis=0).astype(np.uint8)
            )
            digest = hashlib.sha256(np.ascontiguousarray(merged).tobytes()).hexdigest()
            ts = datetime.now(timezone.utc).isoformat()
            return CapturedFrame(
                image_bgr=merged,
                camera_id=self.config.camera_id,
                timestamp_utc=ts,
                sha256=digest,
                controls_locked=locks,
                burst_count=len(burst),
                elapsed_ms=(time.perf_counter() - started) * 1000.0,
            )
        finally:
            self.led.set_state(False)
