"""Presentation only: old/new masks and row/column support curves."""

import cv2
import numpy as np


def _panel(frame: np.ndarray, lines: list[str], width: int = 620) -> np.ndarray:
    resized = cv2.resize(frame, (width, round(frame.shape[0] * width / frame.shape[1])))
    banner = np.full((150, width, 3), 25, np.uint8)
    for i, line in enumerate(lines):
        cv2.putText(banner, line, (8, 20 + 20 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.39, (240, 240, 240), 1, cv2.LINE_AA)
    return cv2.vconcat([resized, banner])


def vẽ_so_sánh_cải_tiến(frame: np.ndarray, old, new, pockets: dict, name: str) -> np.ndarray:
    panels = [_panel(frame, [name, "INPUT | preview resized only", "Masks and analysis use full resolution"])]
    for label, result in (("BEFORE", old), ("AFTER", new)):
        visual = result.ảnh_đã_căn.copy()
        selected = result.mask_lõi > 0
        visual[selected] = (visual[selected] * 0.35 + np.array([0, 220, 0]) * 0.65).astype(np.uint8)
        for mask in pockets.values():
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(visual, contours, -1, (0, 255, 255), 1)
        report = result.báo_cáo
        lines = [label, report["tray_state"], "Global quality: " + str(report["quality"]["đạt"])]
        lines += [f"Pocket {i + 1}: {row['state']}" for i, row in enumerate(report["pockets"])]
        panels.append(_panel(visual, lines))
    return cv2.hconcat(panels)


def vẽ_phân_bố(profiles: dict, title: str) -> np.ndarray:
    canvas = np.full((440, 900, 3), 24, np.uint8)
    cv2.putText(canvas, title + " | ref yellow, current green | original positions", (10, 24),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (240, 240, 240), 1)
    for i, (axis, data) in enumerate(profiles["axes"].items()):
        top = 50 + i * 190
        ceiling = max(1, max(data["reference_counts"]), max(data["current_counts"]))
        for key, color in (("reference_counts", (0, 255, 255)), ("current_counts", (0, 210, 0))):
            counts = np.asarray(data[key])
            points = np.column_stack((np.linspace(20, 880, len(counts)), top + 145 - counts / ceiling * 130)).astype(np.int32)
            cv2.polylines(canvas, [points], False, color, 1, cv2.LINE_AA)
        cv2.putText(canvas, f"{axis} | shape distance after translation: {data['distribution_distance']:.3f}",
                    (20, top + 165), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (240, 240, 240), 1)
    return canvas


def vẽ_bằng_chứng_vùng(result, pockets: dict) -> np.ndarray:
    frame = result.ảnh_đã_căn.copy()
    inner = np.zeros(result.mask_lõi.shape, np.uint8)
    boundary = np.zeros_like(inner)
    rows = {row["pocket_id"]: row for row in result.báo_cáo["pockets"]}
    for key, mask in pockets.items():
        radius = rows[key].get("region_evidence", {}).get("edge_radius_px", 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1,) * 2)
        eroded, dilated = cv2.erode(mask, kernel), cv2.dilate(mask, kernel)
        inner = cv2.bitwise_or(inner, eroded)
        boundary = cv2.bitwise_or(boundary, cv2.subtract(dilated, eroded))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(frame, contours, -1, (0, 255, 255), 1)
    changed = result.mask_lõi > 0
    for selection, color in (
        (changed & (inner > 0), (0, 220, 0)),
        (changed & (boundary > 0), (220, 0, 220)),
        (changed & (inner == 0) & (boundary == 0), (0, 0, 255)),
    ):
        frame[selection] = (frame[selection] * 0.3 + np.array(color) * 0.7).astype(np.uint8)
    return _panel(frame, ["GREEN: inner | MAGENTA: boundary | RED: outside",
                          "YELLOW: pocket boundary | evidence only, no pixels discarded"], width=932)
