"""Unit tests for Homogeneous Matrix Grid Inspector (Bản 1 - Fallback Baseline)."""

import pytest
import numpy as np
import cv2

from src.ai_vision.inspection.matrix_grid_inspector import (
    MatrixGridInspector,
    GridCell,
    MatrixAuditResult,
    MatrixDeltaResult,
)


def test_grid_generation():
    inspector = MatrixGridInspector(default_grid_size=(2, 4), tray_dimensions=(800, 400))
    cells = inspector.generate_grid(rows=2, cols=4, tray_shape=(800, 400))

    assert len(cells) == 8
    for idx, cell in enumerate(cells):
        assert cell.slot_index == idx + 1
        x, y, w, h = cell.bbox
        assert x >= 0 and y >= 0
        assert x + w <= 800
        assert y + h <= 400
        # Check core bbox is inside cell bbox
        cx, cy, cw, ch = cell.core_bbox
        assert cx >= x and cy >= y
        assert cx + cw <= x + w
        assert cy + ch <= y + h


def test_matrix_occupancy_evaluation_and_speed():
    inspector = MatrixGridInspector(default_grid_size=(2, 3), tray_dimensions=(600, 300))
    cells = inspector.generate_grid(rows=2, cols=3, tray_shape=(600, 300))

    # Tạo ảnh khay giả lập: nền xốp đen, các hốc có đáy Neon Cyan (Rỗng)
    tray_img = np.zeros((300, 600, 3), dtype=np.uint8)

    # Đáy hốc màu Cyan dạ quang (HSV: H ~ 90, S ~ 200, V ~ 200 -> BGR ~ (200, 200, 0))
    cyan_bgr = (200, 200, 0)
    for cell in cells:
        x, y, w, h = cell.bbox
        cv2.rectangle(tray_img, (x+2, y+2), (x+w-2, y+h-2), cyan_bgr, -1)

    # Đặt một vật thể kim loại màu xám đen vào hốc 1 (R1C1) và hốc 4 (R2C1)
    metal_gray = (50, 50, 50)
    c1 = cells[0]
    cv2.rectangle(tray_img, (c1.bbox[0]+10, c1.bbox[1]+10), (c1.bbox[0]+c1.bbox[2]-10, c1.bbox[1]+c1.bbox[3]-10), metal_gray, -1)
    c4 = cells[3]
    cv2.rectangle(tray_img, (c4.bbox[0]+10, c4.bbox[1]+10), (c4.bbox[0]+c4.bbox[2]-10, c4.bbox[1]+c4.bbox[3]-10), metal_gray, -1)

    # Chạy kiểm định
    result = inspector.evaluate_matrix(tray_img, cells=cells, rows=2, cols=3)

    assert result.total_slots == 6
    assert result.occupied_count == 2
    assert result.vacant_count == 4
    # Hốc 1 và 4 phải là 1 (Occupied), còn lại là 0 (Vacant)
    assert result.state_matrix[0][0] == 1
    assert result.state_matrix[1][0] == 1
    assert result.state_matrix[0][1] == 0
    assert result.state_matrix[0][2] == 0
    # Thời gian xử lý phải cực nhanh (< 25ms)
    assert result.execution_time_ms < 25.0


def test_matrix_delta_transactions():
    # Ban đầu: có 3 vật thể ở slot 1, 2, 3
    s0 = [
        [1, 1, 1],
        [0, 0, 0]
    ]

    # Kịch bản 1: Mượn vật ở slot 2 (1 -> 0)
    s_borrow = [
        [1, 0, 1],
        [0, 0, 0]
    ]
    res_borrow = MatrixGridInspector.compute_matrix_delta(s0, s_borrow)
    assert res_borrow.transaction_type == "BORROW"
    assert res_borrow.is_valid_transaction is True
    assert res_borrow.borrowed_slots == [2]
    assert res_borrow.returned_slots == []

    # Kịch bản 2: Trả tự do vào slot 5 (0 -> 1)
    s_return = [
        [1, 1, 1],
        [0, 1, 0]
    ]
    res_return = MatrixGridInspector.compute_matrix_delta(s0, s_return)
    assert res_return.transaction_type == "RETURN"
    assert res_return.is_valid_transaction is True
    assert res_return.borrowed_slots == []
    assert res_return.returned_slots == [5]

    # Kịch bản 3: Không có thay đổi
    res_no_change = MatrixGridInspector.compute_matrix_delta(s0, s0)
    assert res_no_change.transaction_type == "NO_CHANGE"
    assert res_no_change.is_valid_transaction is True

    # Kịch bản 4: Bất thường (vừa lấy vừa trả cùng lúc hoặc lấy nhiều món)
    s_anomaly = [
        [0, 0, 1],
        [1, 0, 0]
    ]
    res_anomaly = MatrixGridInspector.compute_matrix_delta(s0, s_anomaly)
    assert res_anomaly.transaction_type == "MULTIPLE_CHANGES_ANOMALY"
    assert res_anomaly.is_valid_transaction is False
