"""Deterministic lens undistortion and fiducial (AprilTag/ArUco) tray rectification."""

from time import perf_counter

import cv2
import numpy as np

from src.dung_chung.types import CameraCalibration, FiducialSpec, RectificationResult

_ARUCO_DICTS = {
    "DICT_APRILTAG_36h11": cv2.aruco.DICT_APRILTAG_36h11,
    "DICT_4X4_50": cv2.aruco.DICT_4X4_50,
}


def get_aruco_dictionary(name: str):
    if name not in _ARUCO_DICTS:
        raise ValueError(f"Unsupported fiducial dictionary '{name}'. Supported: {sorted(_ARUCO_DICTS)}.")
    return cv2.aruco.getPredefinedDictionary(_ARUCO_DICTS[name])


def undistort_image_and_points(
    image_bgr: np.ndarray,
    points_xy: np.ndarray | None,
    calibration: CameraCalibration | None,
) -> tuple[np.ndarray, np.ndarray | None]:
    if calibration is None:
        return image_bgr, points_xy
    h, w = image_bgr.shape[:2]
    cal_w, cal_h = calibration.image_size_wh
    if (w, h) != (cal_w, cal_h):
        raise ValueError(f"Image size {(w, h)} does not match camera calibration {(cal_w, cal_h)}.")
    camera_k = np.asarray(calibration.camera_matrix, dtype=np.float64)
    dist = np.asarray(calibration.dist_coeffs, dtype=np.float64)
    new_k, _ = cv2.getOptimalNewCameraMatrix(camera_k, dist, (w, h), 0.0, (w, h))
    undistorted = cv2.undistort(image_bgr, camera_k, dist, None, new_k)
    if points_xy is None:
        return undistorted, None
    pts = np.asarray(points_xy, dtype=np.float64).reshape(-1, 1, 2)
    mapped = cv2.undistortPoints(pts, camera_k, dist, P=new_k).reshape(-1, 2).astype(np.float32)
    return undistorted, mapped


def _canonical_tag_centers(spec: FiducialSpec, target_size_wh: tuple[int, int]) -> np.ndarray:
    width, height = target_size_wh
    if width < 16 or height < 16:
        raise ValueError("Target rectified size must be at least 16x16.")
    if spec.tray_width_mm <= 0 or spec.tray_height_mm <= 0:
        raise ValueError("Tray physical dimensions in mm must be positive.")
    mx = (spec.tag_margin_mm / spec.tray_width_mm) * width
    my = (spec.tag_margin_mm / spec.tray_height_mm) * height
    if mx >= width * 0.4 or my >= height * 0.4:
        raise ValueError("Tag margin is too large relative to tray physical dimensions.")
    return np.asarray([
        [mx, my],
        [width - 1.0 - mx, my],
        [width - 1.0 - mx, height - 1.0 - my],
        [mx, height - 1.0 - my],
    ], dtype=np.float32)


def _solve_homography_and_warp(
    image_bgr: np.ndarray,
    src_pts: np.ndarray,
    dst_pts: np.ndarray,
    target_size_wh: tuple[int, int],
    tray_width_mm: float,
    tray_height_mm: float,
) -> tuple[np.ndarray, np.ndarray, float, float]:
    width, height = target_size_wh
    if src_pts.shape != (4, 2) or not np.isfinite(src_pts).all():
        raise ValueError("Expected four finite 2D source points in TL, TR, BR, BL order.")
    poly = np.rint(src_pts).astype(np.int32).reshape((-1, 1, 2))
    if not cv2.isContourConvex(poly) or abs(float(cv2.contourArea(src_pts.reshape((-1, 1, 2))))) < 100.0:
        raise ValueError("Source quadrilateral is non-convex or degenerate.")
    matrix = cv2.getPerspectiveTransform(src_pts.astype(np.float32), dst_pts.astype(np.float32))
    projected = cv2.perspectiveTransform(src_pts.reshape(1, -1, 2).astype(np.float32), matrix).reshape(-1, 2)
    reproj_err = float(np.max(np.linalg.norm(projected - dst_pts, axis=1)))
    if not np.isfinite(reproj_err) or reproj_err > 2.0:
        raise ValueError(f"Homography reprojection error too high: {reproj_err:.3f} px.")
    rectified = cv2.warpPerspective(
        image_bgr, matrix, (width, height),
        flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE,
    )
    px_per_mm = float(0.5 * ((width / tray_width_mm) + (height / tray_height_mm)))
    return rectified, matrix, px_per_mm, reproj_err


def detect_and_rectify_fiducial(
    image_bgr: np.ndarray,
    spec: FiducialSpec,
    target_size_wh: tuple[int, int],
    camera_calibration: CameraCalibration | None = None,
) -> RectificationResult:
    """Detect all 4 tray fiducial markers, verifying physical tray ID, and rectify."""
    started = perf_counter()
    if len(spec.tag_ids_tl_tr_br_bl) != 4 or len(set(spec.tag_ids_tl_tr_br_bl)) != 4:
        raise ValueError("FiducialSpec requires 4 unique tag IDs in TL, TR, BR, BL order.")
    working, _ = undistort_image_and_points(image_bgr, None, camera_calibration)
    gray = cv2.cvtColor(working, cv2.COLOR_BGR2GRAY)
    dictionary = get_aruco_dictionary(spec.dictionary_name)
    params = cv2.aruco.DetectorParameters()
    params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    detector = cv2.aruco.ArucoDetector(dictionary, params)
    corners_list, ids, _ = detector.detectMarkers(gray)
    detected: dict[int, np.ndarray] = {}
    if ids is not None:
        for marker_corners, marker_id in zip(corners_list, ids.ravel()):
            detected[int(marker_id)] = np.asarray(marker_corners, dtype=np.float32).reshape(4, 2).mean(axis=0)
    missing = [tag_id for tag_id in spec.tag_ids_tl_tr_br_bl if tag_id not in detected]
    if missing:
        raise ValueError(
            f"Tray '{spec.tray_id}' fiducial localization failed; missing tag IDs {missing} "
            f"(detected: {sorted(detected)})."
        )
    src_pts = np.asarray([detected[tag_id] for tag_id in spec.tag_ids_tl_tr_br_bl], dtype=np.float32)
    dst_pts = _canonical_tag_centers(spec, target_size_wh)
    rectified, matrix, px_per_mm, reproj_err = _solve_homography_and_warp(
        working, src_pts, dst_pts, target_size_wh, spec.tray_width_mm, spec.tray_height_mm,
    )
    return RectificationResult(
        rectified_bgr=rectified,
        corners_raw_tl_tr_br_bl=src_pts,
        homography_3x3=matrix,
        px_per_mm=px_per_mm,
        localization_method="FIDUCIAL_TAGS",
        decoded_tag_ids=spec.tag_ids_tl_tr_br_bl,
        reprojection_error_px=reproj_err,
        elapsed_ms=(perf_counter() - started) * 1000.0,
    )


def rectify_explicit_corners(
    image_bgr: np.ndarray,
    corners_tl_tr_br_bl: np.ndarray,
    target_size_wh: tuple[int, int],
    tray_width_mm: float,
    tray_height_mm: float,
    camera_calibration: CameraCalibration | None = None,
) -> RectificationResult:
    """Rectify using caller-supplied outer tray corners (TL, TR, BR, BL)."""
    started = perf_counter()
    width, height = target_size_wh
    working, mapped_pts = undistort_image_and_points(
        image_bgr, np.asarray(corners_tl_tr_br_bl, dtype=np.float32), camera_calibration,
    )
    dst_pts = np.asarray(
        [[0.0, 0.0], [width - 1.0, 0.0], [width - 1.0, height - 1.0], [0.0, height - 1.0]],
        dtype=np.float32,
    )
    rectified, matrix, px_per_mm, reproj_err = _solve_homography_and_warp(
        working, mapped_pts, dst_pts, target_size_wh, tray_width_mm, tray_height_mm,
    )
    return RectificationResult(
        rectified_bgr=rectified,
        corners_raw_tl_tr_br_bl=mapped_pts,
        homography_3x3=matrix,
        px_per_mm=px_per_mm,
        localization_method="EXPLICIT_CORNERS",
        decoded_tag_ids=(),
        reprojection_error_px=reproj_err,
        elapsed_ms=(perf_counter() - started) * 1000.0,
    )


def render_fiducial_tray_canvas(
    spec: FiducialSpec,
    size_wh: tuple[int, int],
    bg_bgr: tuple[int, int, int] = (35, 35, 38),
    tag_size_px: int = 56,
    quiet_zone_px: int = 12,
) -> np.ndarray:
    """Render a clean tray canvas with 4 white-bordered AprilTag/ArUco markers."""
    width, height = size_wh
    canvas = np.full((height, width, 3), bg_bgr, dtype=np.uint8)
    dictionary = get_aruco_dictionary(spec.dictionary_name)
    centers = _canonical_tag_centers(spec, size_wh)
    half_tag = tag_size_px // 2
    half_pad = half_tag + quiet_zone_px
    for tag_id, (cx, cy) in zip(spec.tag_ids_tl_tr_br_bl, centers):
        cx_i, cy_i = int(round(cx)), int(round(cy))
        y0, y1 = max(0, cy_i - half_pad), min(height, cy_i + half_pad)
        x0, x1 = max(0, cx_i - half_pad), min(width, cx_i + half_pad)
        canvas[y0:y1, x0:x1] = (250, 250, 250)
        marker_gray = cv2.aruco.generateImageMarker(dictionary, tag_id, tag_size_px)
        marker_bgr = cv2.cvtColor(marker_gray, cv2.COLOR_GRAY2BGR)
        my0, my1 = cy_i - half_tag, cy_i - half_tag + tag_size_px
        mx0, mx1 = cx_i - half_tag, cx_i - half_tag + tag_size_px
        if my0 >= 0 and mx0 >= 0 and my1 <= height and mx1 <= width:
            canvas[my0:my1, mx0:mx1] = marker_bgr
    return canvas
