"""Ảnh quan sát chất lượng căn chỉnh trên vùng nền ổn định."""

import cv2
import numpy as np


def vẽ_so_sánh_căn_chỉnh(
    baseline: np.ndarray,
    stable_mask: np.ndarray,
    full_aligned: np.ndarray,
    stable_aligned: np.ndarray,
    full_score: float,
    stable_score: float,
) -> np.ndarray:
    gray_base = cv2.cvtColor(baseline, cv2.COLOR_BGR2GRAY)
    panels = [baseline.copy(), cv2.cvtColor(stable_mask, cv2.COLOR_GRAY2BGR)]
    for image in (full_aligned, stable_aligned):
        residual = cv2.absdiff(gray_base, cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
        residual[stable_mask == 0] = 0
        panels.append(cv2.applyColorMap(np.clip(residual.astype(np.float32) * 8, 0, 255).astype(np.uint8), cv2.COLORMAP_TURBO))
    labels = ("Baseline", "Nen on dinh (trang)", f"ECC toan anh {full_score:.3f}", f"ECC nen on dinh {stable_score:.3f}")
    for panel, label in zip(panels, labels):
        cv2.rectangle(panel, (0, 0), (panel.shape[1], 25), (20, 20, 20), -1)
        cv2.putText(panel, label, (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    return cv2.vconcat((cv2.hconcat(panels[:2]), cv2.hconcat(panels[2:])))
