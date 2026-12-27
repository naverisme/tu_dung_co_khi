"""Render setup inspection evidence and review reasons."""

import cv2
import numpy as np

from ..các_mô_đun.kiểm_tra_theo_setup.luồng_kiểm_tra import KếtQuảKiểmTraSetup


def vẽ_kiểm_tra_setup(kết_quả: KếtQuảKiểmTraSetup, masks_hốc: dict, tên: str) -> np.ndarray:
    frame = kết_quả.ảnh_đã_căn.copy()
    core = kết_quả.mask_lõi > 0
    frame[core] = (frame[core].astype(np.float32) * 0.35 + np.array([0, 200, 0]) * 0.65).astype(np.uint8)
    for key, mask in masks_hốc.items():
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(frame, contours, -1, (0, 255, 255), 1, cv2.LINE_AA)
    quality = kết_quả.báo_cáo["quality"]
    lines = [tên + (" | SETUP REPLAY" if kết_quả.báo_cáo.get("setup_replay") else ""),
             "Quality: " + ("OK" if quality["đạt"] else ", ".join(quality["lý_do"])),
             "Tray: " + kết_quả.báo_cáo["tray_state"]]
    summary = kết_quả.báo_cáo.get("summary")
    if summary:
        lines.append(f"Known defect: {summary['has_known_defect']} | Review: {summary['needs_review']} | Setup complete: {summary['setup_complete']}")
    lines += [f"Pocket {i + 1}: {row['state']}" for i, row in enumerate(kết_quả.báo_cáo["pockets"])]
    banner = np.full((max(130, 15 + len(lines) * 23), frame.shape[1], 3), 24, np.uint8)
    for index, line in enumerate(lines):
        cv2.putText(banner, line, (9, 21 + index * 23), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (240, 240, 240), 1, cv2.LINE_AA)
    return cv2.vconcat((frame, banner))
