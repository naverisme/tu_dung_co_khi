"""VIS-02: validate tray quadrilaterals and rectify them to a top-down image."""

from dataclasses import dataclass
from typing import Iterable, Tuple

import cv2
import numpy as np


class RectificationError(ValueError):
    """Raised when tray corners cannot form a safe perspective transform."""


@dataclass(frozen=True)
class RectificationResult:
    """Perspective-corrected tray plus transforms for traceable overlays."""

    rectified_bgr: np.ndarray
    corners_raw: Tuple[Tuple[int, int], ...]
    homography: np.ndarray
    inverse_homography: np.ndarray


class TrayRectifier:
    """Maps a raw tray quadrilateral to a stable top-down coordinate system."""

    def __init__(self, target_size: Tuple[int, int] = (800, 400)):
        width, height = target_size
        if width <= 1 or height <= 1:
            raise ValueError("target_size must be at least 2x2.")
        self.target_size = (int(width), int(height))

    def rectify(
        self,
        frame_bgr: np.ndarray,
        corners: Iterable[Iterable[float]],
    ) -> RectificationResult:
        source, homography, inverse = self.validate_transform(frame_bgr, corners)
        rectified = cv2.warpPerspective(
            frame_bgr, homography, self.target_size, flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
        )
        serialized = tuple((int(round(x)), int(round(y))) for x, y in source)
        return RectificationResult(rectified, serialized, homography, inverse)

    def validate_transform(
        self, frame_bgr: np.ndarray, corners: Iterable[Iterable[float]],
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Validate the same geometry as rectify, without allocating warped pixels."""
        self._validate_frame(frame_bgr)
        source = self._validated_corners(corners, frame_bgr.shape[:2])
        target_width, target_height = self.target_size
        destination = np.array(
            [
                [0, 0],
                [target_width - 1, 0],
                [target_width - 1, target_height - 1],
                [0, target_height - 1],
            ],
            dtype=np.float32,
        )
        homography = cv2.getPerspectiveTransform(source, destination)
        if not np.isfinite(homography).all() or abs(np.linalg.det(homography)) < 1e-12:
            raise RectificationError("RECTIFICATION_INVALID: homography is singular.")
        inverse = cv2.getPerspectiveTransform(destination, source)
        return source, homography, inverse

    @staticmethod
    def _validate_frame(frame_bgr: np.ndarray) -> None:
        if not isinstance(frame_bgr, np.ndarray) or frame_bgr.size == 0:
            raise RectificationError("INVALID_FRAME: expected a non-empty BGR image.")
        if frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3 or frame_bgr.dtype != np.uint8:
            raise RectificationError("INVALID_FRAME: expected uint8 BGR pixels.")

    @staticmethod
    def _validated_corners(corners: Iterable[Iterable[float]], frame_shape: Tuple[int, int]) -> np.ndarray:
        try:
            points = np.asarray(tuple(corners), dtype=np.float32)
        except (TypeError, ValueError) as error:
            raise RectificationError("RECTIFICATION_INVALID: four numeric corners are required.") from error
        if points.shape != (4, 2) or not np.isfinite(points).all():
            raise RectificationError("RECTIFICATION_INVALID: four finite [x, y] corners are required.")

        height, width = frame_shape
        if np.any(points[:, 0] < 0) or np.any(points[:, 0] >= width) or np.any(points[:, 1] < 0) or np.any(points[:, 1] >= height):
            raise RectificationError("RECTIFICATION_INVALID: tray corners must lie inside the raw frame.")
        contour = points.reshape((-1, 1, 2))
        area = abs(float(cv2.contourArea(contour)))
        if area < width * height * 0.01:
            raise RectificationError("RECTIFICATION_INVALID: tray quadrilateral is too small.")
        if not cv2.isContourConvex(contour.astype(np.int32)):
            raise RectificationError("RECTIFICATION_INVALID: tray corners must make a convex quadrilateral.")
        edge_lengths = np.linalg.norm(points - np.roll(points, -1, axis=0), axis=1)
        if np.any(edge_lengths < 2.0):
            raise RectificationError("RECTIFICATION_INVALID: tray quadrilateral has a degenerate edge.")
        return points
