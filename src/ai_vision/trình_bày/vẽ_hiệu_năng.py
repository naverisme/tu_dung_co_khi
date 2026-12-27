"""Benchmark visualization, independent from inspection decisions."""

import cv2
import numpy as np


def vẽ_hiệu_năng(cases: list[dict]) -> np.ndarray:
    canvas = np.full((100 + 110 * len(cases), 1100, 3), 24, np.uint8)
    cv2.putText(canvas, "test1 | median core time (ms) | not camera-to-result latency", (15, 28),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (240, 240, 240), 1, cv2.LINE_AA)
    colors = [(90, 140, 240), (240, 180, 80), (90, 210, 90)]
    ceiling = max(row["p50_ms"] for case in cases for row in case["modes"].values())
    for index, case in enumerate(cases):
        top = 70 + 110 * index
        cv2.putText(canvas, case["name"], (15, top + 15), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (240, 240, 240), 1)
        for i, (mode, row) in enumerate(case["modes"].items()):
            y = top + i * 28
            length = max(1, round(490 * row["p50_ms"] / max(ceiling, 1)))
            cv2.rectangle(canvas, (270, y), (270 + length, y + 17), colors[i], -1)
            cv2.putText(canvas, f"{mode}: {row['p50_ms']:.1f} ms", (780, y + 14),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.40, colors[i], 1)
    return canvas
