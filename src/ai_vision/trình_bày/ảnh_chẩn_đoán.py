"""Shared image presentation primitives; no segmentation or verdict computation."""

import cv2
import numpy as np


def vẽ_góc_khay(image: np.ndarray, corners: np.ndarray, title: str) -> np.ndarray:
    output = image.copy()
    points = np.rint(corners).astype(np.int32).reshape((-1, 1, 2))
    cv2.polylines(output, [points], True, (0, 255, 255), 3, cv2.LINE_AA)
    for index, point in enumerate(points.reshape((-1, 2))):
        cv2.circle(output, tuple(point), 7, (0, 0, 255), -1, cv2.LINE_AA)
        cv2.putText(output, ("TL", "TR", "BR", "BL")[index], tuple(point + (8, -8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 255), 2, cv2.LINE_AA)
    cv2.rectangle(output, (0, 0), (min(output.shape[1] - 1, 460), 30), (16, 16, 16), -1)
    cv2.putText(output, title, (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                (255, 255, 255), 1, cv2.LINE_AA)
    return output


def gắn_nhãn_ảnh(image: np.ndarray, title: str) -> np.ndarray:
    output = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR) if image.ndim == 2 else image.copy()
    cv2.rectangle(output, (0, 0), (min(output.shape[1] - 1, 520), 28), (16, 16, 16), -1)
    cv2.putText(output, title, (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.48,
                (255, 255, 255), 1, cv2.LINE_AA)
    return output


def ghép_bảng_ảnh(panels: list[tuple[str, np.ndarray]], columns: int = 3) -> np.ndarray:
    if not panels or columns < 1:
        raise ValueError("Diagnostic panels and a positive column count are required.")
    cell_width, cell_height, heading = 480, 300, 28
    cells = []
    for title, image in panels:
        source = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR) if image.ndim == 2 else image
        fitted = cv2.resize(source, (cell_width, cell_height - heading), interpolation=cv2.INTER_AREA)
        cell = np.full((cell_height, cell_width, 3), 20, np.uint8)
        cell[:cell_height - heading] = fitted
        cv2.putText(cell, title, (8, cell_height - 7), cv2.FONT_HERSHEY_SIMPLEX,
                    0.48, (245, 245, 245), 1, cv2.LINE_AA)
        cells.append(cell)
    rows = []
    for start in range(0, len(cells), columns):
        row = cells[start:start + columns]
        while len(row) < columns:
            row.append(np.full_like(cells[0], (12, 12, 12)))
        rows.append(cv2.hconcat(row))
    return cv2.vconcat(rows)
