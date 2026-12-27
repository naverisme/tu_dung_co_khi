"""Transfer user-marked tray corners between two setup photographs."""

import cv2
import numpy as np
from collections import OrderedDict
import hashlib
import threading

from src.ai_vision.preprocessing import TrayRectifier

_REFERENCE_FEATURES = OrderedDict()
_REFERENCE_REGIONS = OrderedDict()
_REFERENCE_BRIGHTNESS = OrderedDict()
_REFERENCE_LOCK = threading.Lock()


def metrics_reference_cache() -> dict:
    """Array payload only; Python keypoints and object overhead are not RSS."""
    with _REFERENCE_LOCK:
        feature_bytes = sum(row[0].nbytes + (row[3].nbytes if row[3] is not None else 0)
                            for row in _REFERENCE_FEATURES.values())
        region_bytes = sum(row[0].nbytes + row[1].nbytes for row in _REFERENCE_REGIONS.values())
        return {"feature_records": len(_REFERENCE_FEATURES), "region_records": len(_REFERENCE_REGIONS),
                "brightness_records": len(_REFERENCE_BRIGHTNESS),
                "retained_array_bytes": feature_bytes + region_bytes,
                "max_retained_array_bytes": 80 * 1024 * 1024,
                "scope": "THIS_PROCESS_ONLY_ARRAY_PAYLOAD_NOT_RSS"}


def _image_key(image: np.ndarray) -> tuple:
    # memoryview avoids a full-frame bytes copy for contiguous BGR inputs.
    contiguous = np.ascontiguousarray(image)
    return image.shape, image.dtype.str, hashlib.sha256(memoryview(contiguous)).hexdigest()


def _detector(method: str):
    if method == "SIFT":
        return cv2.SIFT_create(nfeatures=5000, contrastThreshold=0.01), cv2.NORM_L2
    if method == "ORB":
        return cv2.ORB_create(nfeatures=5000), cv2.NORM_HAMMING
    raise ValueError("Localization method must be SIFT or ORB.")


def _reference_features(image: np.ndarray, method: str):
    key = (method, _image_key(image))
    with _REFERENCE_LOCK:
        if key in _REFERENCE_FEATURES:
            _REFERENCE_FEATURES.move_to_end(key)
            return _REFERENCE_FEATURES[key], True
        gray, scale = _feature_image(image)
        detector, _ = _detector(method)
        points, descriptors = detector.detectAndCompute(gray, None)
        gray.flags.writeable = False
        if descriptors is not None:
            descriptors.flags.writeable = False
        record = (gray, scale, points, descriptors)
        _REFERENCE_FEATURES[key] = record
        while (len(_REFERENCE_FEATURES) > 2 or
               sum(row[0].nbytes + (row[3].nbytes if row[3] is not None else 0)
                   for row in _REFERENCE_FEATURES.values()) > 64 * 1024 * 1024):
            _REFERENCE_FEATURES.popitem(last=False)
        return record, False


def _feature_image(image: np.ndarray, maximum_dimension: int = 1600) -> tuple[np.ndarray, float]:
    height, width = image.shape[:2]
    scale = min(1.0, maximum_dimension / max(height, width))
    if scale < 1.0:
        image = cv2.resize(image, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray), scale


def _candidate(
    name: str, matches: list, source_keypoints: list, target_keypoints: list,
    source_corners: np.ndarray, source_scale: float, target_scale: float,
    source_shape: tuple[int, int], target_shape: tuple[int, int],
) -> dict | None:
    if len(matches) < 8:
        return None
    source = np.float32([source_keypoints[item.queryIdx].pt for item in matches])
    target = np.float32([target_keypoints[item.trainIdx].pt for item in matches])
    matrix, inlier_mask = cv2.findHomography(source, target, cv2.RANSAC, 4.0, maxIters=5000, confidence=0.999)
    if matrix is None or inlier_mask is None:
        return None
    inliers = inlier_mask.ravel().astype(bool)
    count = int(np.count_nonzero(inliers))
    if count < 4:
        return None
    mapped = cv2.perspectiveTransform((source_corners * source_scale).reshape(1, -1, 2), matrix).reshape(-1, 2) / target_scale
    if not np.isfinite(mapped).all() or np.max(np.abs(mapped)) > 100 * max(target_shape):
        return None
    projected = cv2.perspectiveTransform(source[inliers, None, :], matrix).reshape(-1, 2)
    error = float(np.median(np.linalg.norm(projected - target[inliers], axis=1)))
    source_height, source_width = source_shape
    target_height, target_width = target_shape
    support = {
        "source_x": float(np.ptp(source[inliers, 0]) / max(1, source_width)),
        "source_y": float(np.ptp(source[inliers, 1]) / max(1, source_height)),
        "occupied_x": float(np.ptp(target[inliers, 0]) / max(1, target_width)),
        "occupied_y": float(np.ptp(target[inliers, 1]) / max(1, target_height)),
    }
    original_target_height = round(target_height / target_scale)
    original_target_width = round(target_width / target_scale)
    reasons = []
    if count < 10:
        reasons.append("TOO_FEW_INLIERS")
    if count / len(matches) < 0.30:
        reasons.append("LOW_INLIER_RATIO")
    if error > 3.0:
        reasons.append("HIGH_REPROJECTION_ERROR")
    if min(support.values()) < 0.12:
        reasons.append("MATCHES_NOT_SPATIALLY_DISTRIBUTED")
    if (np.any(mapped[:, 0] < 0) or np.any(mapped[:, 0] >= original_target_width)
            or np.any(mapped[:, 1] < 0) or np.any(mapped[:, 1] >= original_target_height)):
        reasons.append("PROJECTED_CORNERS_OUTSIDE_IMAGE")
    elif (not cv2.isContourConvex(np.rint(mapped).astype(np.int32).reshape((-1, 1, 2)))
          or abs(float(cv2.contourArea(mapped.astype(np.float32).reshape((-1, 1, 2))))) < original_target_width * original_target_height * 0.01):
        reasons.append("PROJECTED_TRAY_QUADRILATERAL_INVALID")
    return {"name": name, "mapped": mapped, "inliers": count, "match_count": len(matches),
            "inlier_ratio": float(count / len(matches)), "error": error,
            "support": support, "reasons": reasons, "accepted": not reasons}


def _reference_brightness(source_image: np.ndarray, source_corners: np.ndarray) -> dict:
    """Cache immutable reference statistics, never evidence from the current frame."""
    points = np.asarray(source_corners)
    key = (_image_key(source_image), points.dtype.str, points.tobytes())
    with _REFERENCE_LOCK:
        if key in _REFERENCE_BRIGHTNESS:
            _REFERENCE_BRIGHTNESS.move_to_end(key)
            return dict(_REFERENCE_BRIGHTNESS[key])
    record = _measure_reference_brightness(source_image, source_corners)
    with _REFERENCE_LOCK:
        _REFERENCE_BRIGHTNESS[key] = record
        while len(_REFERENCE_BRIGHTNESS) > 2:
            _REFERENCE_BRIGHTNESS.popitem(last=False)
    return dict(record)


def _measure_reference_brightness(source_image: np.ndarray, source_corners: np.ndarray) -> dict:
    source_gray = cv2.cvtColor(source_image, cv2.COLOR_BGR2GRAY)
    source_mask = np.zeros(source_gray.shape, np.uint8)
    cv2.fillPoly(source_mask, [np.rint(source_corners).astype(np.int32)], 255)
    short_side = min(np.linalg.norm(source_corners[(i + 1) % 4] - source_corners[i]) for i in range(4))
    radius = max(5, round(0.025 * short_side))
    inner = cv2.erode(source_mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE,
                                                              (radius * 2 + 1, radius * 2 + 1))) > 0
    outer = (cv2.dilate(source_mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE,
                                                                (radius * 4 + 1, radius * 4 + 1))) > 0) & (source_mask == 0)
    if not np.any(inner) or not np.any(outer):
        return {"reason": "NO_INTERIOR_OR_SURROUNDING_PIXELS"}
    inside_median = float(np.median(source_gray[inner]))
    outside_median = float(np.median(source_gray[outer]))
    if inside_median < 145 or inside_median - outside_median < 55:
        return {"reason": "TRAY_NOT_DISTINCTLY_BRIGHT"}
    maximum_side = max(np.linalg.norm(source_corners[(i + 1) % 4] - source_corners[i]) for i in range(4))
    return {"threshold": round(max(150, min(220, inside_median + 5))),
            "close_radius": max(3, round(0.02 * short_side)),
            "maximum_gap": max(10.0, 0.04 * maximum_side)}


def _reference_regions(image: np.ndarray, corners: np.ndarray, scale: float, shape: tuple):
    points = np.asarray(corners)
    key = (_image_key(image), points.dtype.str, points.tobytes(), scale, shape)
    with _REFERENCE_LOCK:
        if key in _REFERENCE_REGIONS:
            _REFERENCE_REGIONS.move_to_end(key)
            return _REFERENCE_REGIONS[key], True
    tray_mask = np.zeros(shape, np.uint8)
    cv2.fillPoly(tray_mask, [np.rint(corners * scale).astype(np.int32)], 255)
    sides = [np.linalg.norm((corners[(index + 1) % 4] - corners[index]) * scale)
             for index in range(4)]
    margin = max(12, round(0.12 * min(sides)))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (margin * 2 + 1, margin * 2 + 1))
    nearby = cv2.dilate(tray_mask, kernel)
    tray_mask.flags.writeable = nearby.flags.writeable = False
    record = (tray_mask, nearby, tuple(sides))
    with _REFERENCE_LOCK:
        _REFERENCE_REGIONS[key] = record
        while (len(_REFERENCE_REGIONS) > 2 or
               sum(row[0].nbytes + row[1].nbytes for row in _REFERENCE_REGIONS.values()) > 16 * 1024 * 1024):
            _REFERENCE_REGIONS.popitem(last=False)
    return record, False


def _bright_tray_corners(
    source_image: np.ndarray, target_image: np.ndarray,
    source_corners: np.ndarray, predicted: np.ndarray,
) -> tuple[np.ndarray | None, dict]:
    """Use fresh target contours and cached reference-only brightness statistics."""
    reference = _reference_brightness(source_image, source_corners)
    if "reason" in reference:
        return None, reference

    target_gray = cv2.cvtColor(target_image, cv2.COLOR_BGR2GRAY)
    threshold = reference["threshold"]
    bright = np.uint8(target_gray >= threshold) * 255
    close_radius = reference["close_radius"]
    close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,
                                              (close_radius * 2 + 1, close_radius * 2 + 1))
    bright = cv2.morphologyEx(bright, cv2.MORPH_CLOSE, close_kernel)
    contours, _ = cv2.findContours(bright, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    predicted_area = abs(float(cv2.contourArea(predicted.astype(np.float32))))
    maximum_gap = reference["maximum_gap"]
    best = None
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:12]:
        area = float(cv2.contourArea(contour))
        if not 0.60 * predicted_area <= area <= 1.35 * predicted_area:
            continue
        hull = cv2.convexHull(contour)
        perimeter = cv2.arcLength(hull, True)
        vertices = cv2.approxPolyDP(hull, 0.02 * perimeter, True).reshape(-1, 2).astype(np.float32)
        if not 4 <= len(vertices) <= 12:
            continue
        distances = np.linalg.norm(predicted[:, None, :] - vertices[None, :, :], axis=2)
        indices = np.argmin(distances, axis=1)
        if len(set(indices.tolist())) != 4:
            continue
        selected = vertices[indices]
        gaps = distances[np.arange(4), indices]
        if np.max(gaps) > maximum_gap:
            continue
        if not cv2.isContourConvex(selected.astype(np.int32).reshape(-1, 1, 2)):
            continue
        height, width = target_gray.shape
        if np.any(selected[:, 0] <= 0) or np.any(selected[:, 0] >= width - 1) or np.any(selected[:, 1] <= 0) or np.any(selected[:, 1] >= height - 1):
            continue
        score = float(np.max(gaps))
        if best is None or score < best[0]:
            best = (score, selected, area)
    if best is None:
        return None, {"reason": "NO_CONSISTENT_BRIGHT_TRAY_CONTOUR", "threshold": threshold}
    return best[1], {"reason": "BRIGHT_TRAY_CONTOUR", "threshold": threshold,
                     "maximum_corner_gap_px": round(best[0], 2),
                     "contour_area_fraction": round(best[2] / predicted_area, 3)}


def _corner_consensus(chosen: dict, candidates: dict, tolerance: float) -> tuple[dict, bool, list[str]]:
    """Reject conflicting reliable estimates; weak estimates cannot veto a consensus."""
    differences = {}
    trusted = [candidate for candidate in candidates.values()
               if candidate is not None and candidate["accepted"]]
    agreeing_trusted = [candidate["name"] for candidate in trusted
                       if np.max(np.linalg.norm(chosen["mapped"] - candidate["mapped"], axis=1)) <= tolerance]
    for name, other in candidates.items():
        if other is None or other is chosen:
            continue
        differences[name] = round(float(np.max(np.linalg.norm(
            chosen["mapped"] - other["mapped"], axis=1))), 2)
    if len(agreeing_trusted) >= 2:
        # A rejected fit (for example, features only inside a moving object)
        # is diagnostic evidence, not a competing estimate of tray geometry.
        conflicts = [name for name, gap in differences.items()
                     if candidates[name]["accepted"] and gap > tolerance]
    else:
        # A lone reliable fit still needs protection against plausible competing
        # geometry. This keeps ambiguous or unrelated scenes on the safe path.
        conflicts = [name for name, gap in differences.items()
                     if gap > tolerance and candidates[name]["inliers"] >= 30
                     and candidates[name]["inlier_ratio"] >= 0.30]
    return differences, not conflicts, agreeing_trusted


def tham_chiếu_bốn_góc(
    source_image: np.ndarray, target_image: np.ndarray, source_corners: np.ndarray,
    method: str = "SIFT",
) -> tuple[np.ndarray, dict]:
    """Use nearby static scene features and reject disagreeing geometric estimates."""
    widths = [np.linalg.norm(source_corners[1] - source_corners[0]),
              np.linalg.norm(source_corners[2] - source_corners[3])]
    heights = [np.linalg.norm(source_corners[3] - source_corners[0]),
               np.linalg.norm(source_corners[2] - source_corners[1])]
    TrayRectifier((max(2, round(float(max(widths)))), max(2, round(float(max(heights)))))).validate_transform(source_image, source_corners)
    (source_gray, source_scale, source_keypoints, source_descriptors), cache_hit = _reference_features(source_image, method)
    target_gray, target_scale = _feature_image(target_image)
    detector, norm = _detector(method)
    target_keypoints, target_descriptors = detector.detectAndCompute(target_gray, None)
    if source_descriptors is None or target_descriptors is None:
        raise ValueError("Không đủ đặc trưng ảnh để tự tham chiếu. Hãy chụp lại rõ nét, giữ toàn bộ khay và vùng xung quanh trong khung hình.")
    pairs = cv2.BFMatcher(norm).knnMatch(source_descriptors, target_descriptors, k=2)
    matches = [pair[0] for pair in pairs if len(pair) >= 2 and pair[0].distance < 0.75 * pair[1].distance]
    if len(matches) < 8:
        raise ValueError(f"Chỉ tìm được {len(matches)} cặp đặc trưng phù hợp. Hãy kiểm tra đúng khay và chụp lại rõ nét, giữ cả vùng xung quanh khay.")

    (tray_mask, nearby_mask, side_lengths), region_cache_hit = _reference_regions(
        source_image, source_corners, source_scale, source_gray.shape)

    def in_region(item, mask):
        x, y = source_keypoints[item.queryIdx].pt
        return mask[min(mask.shape[0] - 1, round(y)), min(mask.shape[1] - 1, round(x))] > 0

    groups = {"near_tray": [item for item in matches if in_region(item, nearby_mask)],
              "whole_scene": matches,
              "tray_interior": [item for item in matches if in_region(item, tray_mask)]}
    candidates = {name: _candidate(name, group, source_keypoints, target_keypoints,
                                   source_corners, source_scale, target_scale,
                                   source_gray.shape, target_gray.shape)
                  for name, group in groups.items()}
    accepted = {name: value for name, value in candidates.items() if value is not None and value["accepted"]}
    chosen = accepted.get("near_tray") or accepted.get("whole_scene") or accepted.get("tray_interior")
    if chosen is None:
        available = [value for value in candidates.values() if value is not None]
        if not available:
            raise ValueError("Không tìm được phép chiếu ổn định giữa hai ảnh. Hãy kiểm tra đúng khay và chụp lại rõ nét với góc nhìn gần ảnh setup.")
        chosen = max(available, key=lambda value: value["inliers"])
    reasons = list(chosen["reasons"])
    tray_size = max(side_lengths) / source_scale
    agreement_tolerance = float(max(8.0, 0.015 * tray_size))
    agreements, consistent, agreeing_trusted = _corner_consensus(
        chosen, candidates, agreement_tolerance)
    if not consistent:
        reasons.append("INCONSISTENT_CORNER_TRANSFER")
    refined, contour_evidence = _bright_tray_corners(source_image, target_image, source_corners, chosen["mapped"])
    if refined is not None and chosen["inliers"] >= 10 and chosen["inlier_ratio"] >= 0.30 and chosen["error"] <= 3.0:
        # The physical tray edge can correct a feature homography biased by
        # parallax or a few moving items, but it must agree with the estimate.
        mapped = refined
        reasons = [reason for reason in reasons if reason not in {
            "PROJECTED_CORNERS_OUTSIDE_IMAGE", "INCONSISTENT_CORNER_TRANSFER"}]
        selected_method = f"{method}_WITH_BRIGHT_TRAY_CONTOUR"
    else:
        mapped = chosen["mapped"]
        selected_method = f"{method}_CONTEXT_AND_TRAY_RANSAC"
    metrics = {
        "keypoints_empty": len(source_keypoints), "keypoints_occupied": len(target_keypoints),
        "ratio_test_matches": chosen["match_count"], "ransac_inliers": chosen["inliers"],
        "inlier_ratio": chosen["inlier_ratio"],
        "median_reprojection_error_px_at_match_scale": chosen["error"],
        "spatial_support_fraction": chosen["support"], "accepted": not reasons,
        "rejection_reasons": sorted(set(reasons)), "method": selected_method,
        "reference_feature_cache_hit": cache_hit,
        "reference_region_cache_hit": region_cache_hit,
        "selected_region": chosen["name"], "corner_agreement_px": agreements,
        "corner_agreement_tolerance_px": round(agreement_tolerance, 2),
        "agreeing_reliable_regions": agreeing_trusted,
        "contour_evidence": contour_evidence,
        "region_evidence": {name: {"matches": len(groups[name]),
                                   "inliers": value["inliers"] if value else 0,
                                   "accepted": value["accepted"] if value else False,
                                   "reasons": value["reasons"] if value else ["NO_STABLE_HOMOGRAPHY"]}
                            for name, value in candidates.items()},
    }
    return mapped, metrics
