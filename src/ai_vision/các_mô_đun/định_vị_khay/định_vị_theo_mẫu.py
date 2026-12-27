"""Transfer a setup-selected tray quadrilateral using current-frame feature matches."""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class ĐịnhVịTheoMẫu:
    góc: np.ndarray
    homography: np.ndarray
    số_khớp: int
    số_inlier: int
    sai_số_trung_vị_px: float
    tỷ_lệ_phủ_inlier: float


def định_vị_theo_mẫu(ảnh_setup: np.ndarray, ảnh: np.ndarray, góc_setup: np.ndarray) -> ĐịnhVịTheoMẫu:
    """Match tray-plane features; no saved current-frame coordinates or fallback."""
    if (ảnh_setup.ndim != 3 or ảnh.ndim != 3 or góc_setup.shape != (4, 2)
            or not np.isfinite(góc_setup).all()):
        raise ValueError("BGR images and four finite setup corners are required.")
    polygon = np.int32(góc_setup).reshape((-1, 1, 2))
    if not cv2.isContourConvex(polygon) or cv2.contourArea(polygon) <= 0:
        raise ValueError("Setup corners must form a convex quadrilateral.")
    mask = np.zeros(ảnh_setup.shape[:2], np.uint8)
    cv2.fillConvexPoly(mask, polygon, 255)
    detector = cv2.SIFT_create(nfeatures=3000)
    source_points, source_desc = detector.detectAndCompute(cv2.cvtColor(ảnh_setup, cv2.COLOR_BGR2GRAY), mask)
    target_points, target_desc = detector.detectAndCompute(cv2.cvtColor(ảnh, cv2.COLOR_BGR2GRAY), None)
    if source_desc is None or target_desc is None:
        raise ValueError("No features available for tray localization.")
    pairs = cv2.BFMatcher(cv2.NORM_L2).knnMatch(source_desc, target_desc, k=2)
    matches = [pair[0] for pair in pairs if len(pair) == 2 and pair[0].distance < 0.70 * pair[1].distance]
    if len(matches) < 8:
        raise ValueError("Insufficient tray feature matches.")
    src = np.float32([source_points[item.queryIdx].pt for item in matches])
    dst = np.float32([target_points[item.trainIdx].pt for item in matches])
    homography, inliers = cv2.findHomography(src, dst, cv2.RANSAC, 3.0)
    if homography is None or inliers is None or not np.isfinite(homography).all():
        raise ValueError("Tray homography estimation failed.")
    selected = inliers.ravel() > 0
    count = int(np.count_nonzero(selected))
    if count < 8 or count / len(matches) < 0.5:
        raise ValueError("Tray match inlier support is too weak.")
    mapped = cv2.perspectiveTransform(src.reshape((-1, 1, 2)), homography).reshape((-1, 2))
    error = float(np.median(np.linalg.norm(mapped[selected] - dst[selected], axis=1)))
    coverage = float(cv2.contourArea(cv2.convexHull(src[selected])) / cv2.contourArea(polygon))
    corners = cv2.perspectiveTransform(np.float32(góc_setup).reshape((-1, 1, 2)), homography).reshape((4, 2))
    area_ratio = cv2.contourArea(corners) / cv2.contourArea(polygon)
    if error > 3 or coverage < 0.20 or not cv2.isContourConvex(corners) or not 0.25 < area_ratio < 4:
        raise ValueError("Tray localization failed geometric checks.")
    if np.any(corners < 0) or np.any(corners[:, 0] >= ảnh.shape[1]) or np.any(corners[:, 1] >= ảnh.shape[0]):
        raise ValueError("Localized tray is cut by the frame boundary.")
    return ĐịnhVịTheoMẫu(corners, homography, len(matches), count, error, coverage)
