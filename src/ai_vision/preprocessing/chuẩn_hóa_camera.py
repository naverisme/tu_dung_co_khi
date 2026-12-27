"""Software lens correction from existing calibration; never infer calibration."""

import cv2
import numpy as np


class BộKhửMéoCamera:
    def __init__(self, model: dict):
        self.size = tuple(model["resolution_wh"])
        self.matrix = np.asarray(model["camera_matrix"], np.float64)
        self.distortion = np.asarray(model["distortion_coefficients"], np.float64).reshape(-1)
        if (len(self.size) != 2 or any(not isinstance(v, int) or not 1 <= v <= 10000 for v in self.size)
                or self.matrix.shape != (3, 3) or not np.isfinite(self.matrix).all()
                or not np.allclose(self.matrix[2], [0, 0, 1]) or self.matrix[0, 0] <= 0 or self.matrix[1, 1] <= 0
                or self.distortion.size not in (4, 5, 8, 12, 14) or not np.isfinite(self.distortion).all()):
            raise ValueError("Invalid camera calibration; no guessed intrinsics are allowed.")
        self.map_x, self.map_y = cv2.initUndistortRectifyMap(self.matrix, self.distortion, None,
                                                          self.matrix, self.size, cv2.CV_32FC1)
        self.map_x.flags.writeable = self.map_y.flags.writeable = False

    @property
    def retained_bytes(self) -> int:
        return self.map_x.nbytes + self.map_y.nbytes

    def apply(self, image: np.ndarray, corners: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if image.dtype != np.uint8 or image.shape != (self.size[1], self.size[0], 3):
            raise ValueError("Camera resolution must match calibration; no implicit scaling.")
        points = np.asarray(corners, np.float32)
        if points.shape != (4, 2) or not np.isfinite(points).all():
            raise ValueError("Four finite source corners required.")
        corrected = cv2.remap(image, self.map_x, self.map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        transformed = cv2.undistortPoints(points.reshape(-1, 1, 2), self.matrix,
                                         self.distortion, P=self.matrix).reshape(4, 2)
        return corrected, transformed
