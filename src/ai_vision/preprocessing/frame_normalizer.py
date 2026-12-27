"""VIS-01: validate BGR frames and remove calibrated lens distortion."""

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import cv2
import numpy as np


class FrameNormalizationError(ValueError):
    """Raised when an image cannot enter the vision preprocessing pipeline."""


@dataclass(frozen=True)
class CameraCalibration:
    """Intrinsic calibration belonging to one camera and capture resolution."""

    camera_id: str
    image_size: Tuple[int, int]
    camera_matrix: np.ndarray
    distortion_coefficients: np.ndarray
    calibration_id: str = ""

    def __post_init__(self) -> None:
        width, height = self.image_size
        matrix = np.asarray(self.camera_matrix, dtype=np.float64)
        distortion = np.asarray(self.distortion_coefficients, dtype=np.float64).reshape(-1)
        if not self.camera_id:
            raise ValueError("camera_id must not be empty.")
        if width <= 0 or height <= 0:
            raise ValueError("image_size must contain positive width and height.")
        if matrix.shape != (3, 3) or not np.isfinite(matrix).all():
            raise ValueError("camera_matrix must be a finite 3x3 matrix.")
        if distortion.size < 4 or not np.isfinite(distortion).all():
            raise ValueError("distortion_coefficients must contain at least four finite values.")
        object.__setattr__(self, "camera_matrix", matrix)
        object.__setattr__(self, "distortion_coefficients", distortion)


@dataclass(frozen=True)
class FrameNormalizationResult:
    """A valid BGR frame, optionally corrected with a calibrated lens model."""

    undistorted_bgr: np.ndarray
    calibration_applied: bool
    calibration_id: Optional[str]


class FrameNormalizer:
    """Validates incoming BGR images and applies lens calibration when supplied.

    No calibration is guessed. In that case, the original pixels are copied so
    downstream stages always own their image array but metadata says correction
    was not applied.
    """

    def __init__(self, calibration: Optional[CameraCalibration] = None):
        self.calibration = calibration
        self._maps: Dict[Tuple[int, int], Tuple[np.ndarray, np.ndarray]] = {}

    def normalize(self, raw_bgr: np.ndarray) -> FrameNormalizationResult:
        self._validate(raw_bgr)
        if self.calibration is None:
            return FrameNormalizationResult(raw_bgr.copy(), False, None)

        height, width = raw_bgr.shape[:2]
        expected_size = self.calibration.image_size
        if (width, height) != expected_size:
            raise FrameNormalizationError(
                "FRAME_SIZE_MISMATCH: received "
                f"{width}x{height}, calibration expects {expected_size[0]}x{expected_size[1]}."
            )
        map_x, map_y = self._maps_for((width, height))
        corrected = cv2.remap(
            raw_bgr,
            map_x,
            map_y,
            interpolation=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
        )
        return FrameNormalizationResult(
            corrected,
            True,
            self.calibration.calibration_id or self.calibration.camera_id,
        )

    def _maps_for(self, image_size: Tuple[int, int]) -> Tuple[np.ndarray, np.ndarray]:
        if image_size not in self._maps:
            assert self.calibration is not None
            self._maps[image_size] = cv2.initUndistortRectifyMap(
                self.calibration.camera_matrix,
                self.calibration.distortion_coefficients,
                None,
                self.calibration.camera_matrix,
                image_size,
                cv2.CV_32FC1,
            )
        return self._maps[image_size]

    @staticmethod
    def _validate(raw_bgr: np.ndarray) -> None:
        if not isinstance(raw_bgr, np.ndarray) or raw_bgr.size == 0:
            raise FrameNormalizationError("INVALID_FRAME: expected a non-empty BGR image.")
        if raw_bgr.ndim != 3 or raw_bgr.shape[2] != 3:
            raise FrameNormalizationError("INVALID_FRAME: expected exactly three BGR channels.")
        if raw_bgr.dtype != np.uint8:
            raise FrameNormalizationError("INVALID_FRAME: expected uint8 BGR pixels.")
