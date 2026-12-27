"""Homogeneous Matrix Grid Inspector (BẢN 1: Bản Dự phòng Cơ sở - Ma trận Hốc Đồng bộ).

Thiết kế chuyên biệt cho khay chứa ma trận hốc đồng nhất M x N:
- Tự động sinh lưới toạ độ (x, y, w, h) đồng bộ cho M hàng x N cột từ 4 góc khay nắn phẳng.
- Bóc tách vùng lõi trung tâm (Core-Zone) của từng ô để triệt tiêu nhiễu viền xốp và bóng đổ.
- Thuật toán nhị phân siêu tốc (Binary Core-Zone Occupancy Evaluator): Thời gian xử lý < 15ms cho toàn bộ khay.
- Hỗ trợ trả tự do (Dynamic Return): Bất kỳ hốc trống nào cũng có thể nhận dụng cụ đồng bộ.
- Phân tích biến thiên trạng thái ma trận (Delta State: Delta = S_after - S_before) để ghi nhận mượn/trả.
"""

from typing import List, Optional, Tuple
from dataclasses import dataclass, field
import time
import cv2
import numpy as np


@dataclass
class GridCell:
    """Định nghĩa một ô hốc trong ma trận M x N."""
    cell_id: str                          # Ví dụ: "R1C1", "R2C3" hoặc "SLOT_01"
    row: int                              # Chỉ số hàng (0-indexed)
    col: int                              # Chỉ số cột (0-indexed)
    slot_index: int                       # Chỉ số tuyến tính 1 .. M*N
    bbox: Tuple[int, int, int, int]       # (x, y, w, h) của toàn bộ ô hốc
    core_bbox: Tuple[int, int, int, int]  # (cx, cy, cw, ch) của vùng lõi (tránh mép viền)
    polygon: List[Tuple[int, int]]        # 4 đỉnh hình chữ nhật của ô


@dataclass
class CellInspectionResult:
    """Kết quả kiểm định trạng thái của một ô hốc đơn lẻ."""
    cell_id: str
    row: int
    col: int
    slot_index: int
    is_occupied: bool                     # True = Có vật thể, False = Rỗng/Trống
    exposure_ratio: float                 # Tỷ lệ màu đáy hốc lộ ra [0.0 .. 1.0]
    core_occupancy_ratio: float           # Tỷ lệ vật thể che phủ vùng lõi [0.0 .. 1.0]
    confidence: float                     # Độ tin cậy phán đoán [0.0 .. 1.0]


@dataclass
class MatrixAuditResult:
    """Kết quả kiểm định tổng thể của khay ma trận M x N."""
    rows: int
    cols: int
    total_slots: int
    occupied_count: int
    vacant_count: int
    state_matrix: List[List[int]]          # Ma trận 0 (Rỗng) và 1 (Có vật)
    cells_detail: List[CellInspectionResult] = field(default_factory=list)
    execution_time_ms: float = 0.0


@dataclass
class MatrixDeltaResult:
    """Kết quả phân tích chênh lệch trạng thái Mượn / Trả (Delta Transaction)."""
    delta_matrix: List[List[int]]         # +1: Trả vào ô này, -1: Mượn từ ô này, 0: Không đổi
    borrowed_slots: List[int]             # Danh sách slot_index bị lấy đi
    returned_slots: List[int]             # Danh sách slot_index được trả vào
    is_valid_transaction: bool           # True nếu chỉ có đúng 1 hành động mượn hoặc trả
    transaction_type: str                 # "BORROW", "RETURN", "NO_CHANGE", "MULTIPLE_CHANGES_ANOMALY"


class MatrixGridInspector:
    """Bộ kiểm tra khay ma trận đồng bộ siêu tốc (Bản 1 - Fallback Baseline)."""

    def __init__(
        self,
        default_grid_size: Tuple[int, int] = (2, 4),   # (rows, cols) ví dụ 2x4 = 8 hốc
        tray_dimensions: Tuple[int, int] = (800, 400),
        core_scale: float = 0.65,                      # Vùng lõi chiếm 65% kích thước mỗi ô
        empty_exposure_threshold: float = 0.70         # Lộ màu đáy >= 70% -> Ô rỗng (VACANT)
    ):
        self.rows, self.cols = default_grid_size
        self.tray_w, self.tray_h = tray_dimensions
        self.core_scale = core_scale
        self.empty_exposure_threshold = empty_exposure_threshold

    def generate_grid(
        self,
        rows: Optional[int] = None,
        cols: Optional[int] = None,
        tray_shape: Optional[Tuple[int, int]] = None,
        margin_x_pct: float = 0.03,                    # Lề an toàn trái/phải 3%
        margin_y_pct: float = 0.05,                    # Lề an toàn trên/dưới 5%
        gap_x_pct: float = 0.02,                       # Khoảng cách giữa các cột
        gap_y_pct: float = 0.03                        # Khoảng cách giữa các hàng
    ) -> List[GridCell]:
        """
        Tự động tính toán toạ độ và sinh lưới M x N ô hốc từ kích thước khay nắn phẳng.
        Không cần chú thích thủ công bằng tay.
        """
        r_count = rows or self.rows
        c_count = cols or self.cols
        w_img, h_img = tray_shape or (self.tray_w, self.tray_h)

        mx = int(w_img * margin_x_pct)
        my = int(h_img * margin_y_pct)
        usable_w = w_img - 2 * mx
        usable_h = h_img - 2 * my

        gap_x = int(usable_w * gap_x_pct / max(1, c_count - 1)) if c_count > 1 else 0
        gap_y = int(usable_h * gap_y_pct / max(1, r_count - 1)) if r_count > 1 else 0

        cell_w = int((usable_w - (c_count - 1) * gap_x) / c_count)
        cell_h = int((usable_h - (r_count - 1) * gap_y) / r_count)

        cells: List[GridCell] = []
        idx = 1
        for r in range(r_count):
            for c in range(c_count):
                x1 = mx + c * (cell_w + gap_x)
                y1 = my + r * (cell_h + gap_y)
                x2 = min(w_img - 1, x1 + cell_w)
                y2 = min(h_img - 1, y1 + cell_h)
                actual_w = x2 - x1
                actual_h = y2 - y1

                # Tính vùng lõi trung tâm (Core-Zone)
                core_w = int(actual_w * self.core_scale)
                core_h = int(actual_h * self.core_scale)
                core_x = x1 + (actual_w - core_w) // 2
                core_y = y1 + (actual_h - core_h) // 2

                polygon = [
                    (x1, y1),
                    (x2, y1),
                    (x2, y2),
                    (x1, y2)
                ]

                cells.append(GridCell(
                    cell_id=f"R{r+1}C{c+1}",
                    row=r,
                    col=c,
                    slot_index=idx,
                    bbox=(x1, y1, actual_w, actual_h),
                    core_bbox=(core_x, core_y, core_w, core_h),
                    polygon=polygon
                ))
                idx += 1

        return cells

    def extract_cavity_mask(self, rectified_bgr: np.ndarray) -> np.ndarray:
        """
        Trích xuất mặt nạ màu nền của đáy hốc (Dual-Color Foam đáy dạ quang hoặc kim loại sáng).
        """
        hsv = cv2.cvtColor(rectified_bgr, cv2.COLOR_BGR2HSV)
        # Lọc dải màu đáy xốp cứu trợ (Cyan / Neon Blue / Green relief)
        mask_neon = cv2.inRange(hsv, np.array([75, 45, 40]), np.array([135, 255, 255]))

        # Nếu không có màu neon đáy (khay xốp đen hoặc khay kim loại), dùng gradient/độ sáng phân kỳ
        if np.count_nonzero(mask_neon) < 1000:
            gray = cv2.cvtColor(rectified_bgr, cv2.COLOR_BGR2GRAY)
            blurred = cv2.GaussianBlur(gray, (5, 5), 0)
            _, mask_neon = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        return mask_neon

    def evaluate_matrix(
        self,
        rectified_bgr: np.ndarray,
        cells: Optional[List[GridCell]] = None,
        rows: Optional[int] = None,
        cols: Optional[int] = None
    ) -> MatrixAuditResult:
        """
        Đánh giá trạng thái Có / Không siêu tốc cho toàn bộ ma trận (thời gian < 15ms).
        """
        start_t = time.perf_counter()
        h_img, w_img = rectified_bgr.shape[:2]

        r_count = rows or self.rows
        c_count = cols or self.cols
        if cells is None:
            cells = self.generate_grid(rows=r_count, cols=c_count, tray_shape=(w_img, h_img))

        # Trích xuất mặt nạ đáy hốc 1 lần cho toàn ảnh (Vectorized)
        cavity_mask = self.extract_cavity_mask(rectified_bgr)

        cell_results: List[CellInspectionResult] = []
        state_matrix = [[0 for _ in range(c_count)] for _ in range(r_count)]

        occupied_count = 0
        vacant_count = 0

        for cell in cells:
            cx, cy, cw, ch = cell.core_bbox
            core_area = max(1, cw * ch)

            # Cắt lát nhanh vùng lõi (Fast numpy slice)
            core_mask = cavity_mask[cy:cy+ch, cx:cx+cw]
            exposed_px = int(np.count_nonzero(core_mask))
            exposure_ratio = exposed_px / float(core_area)

            # Tỷ lệ vật thể che phủ vùng lõi
            occupancy_ratio = 1.0 - exposure_ratio

            # Phán đoán trạng thái: Nếu màu đáy lộ ra >= ngưỡng -> Hốc Rỗng (VACANT)
            if exposure_ratio >= self.empty_exposure_threshold:
                is_occ = False
                vacant_count += 1
                confidence = float(np.clip((exposure_ratio - self.empty_exposure_threshold) / (1.0 - self.empty_exposure_threshold + 1e-5), 0.5, 1.0))
            else:
                is_occ = True
                occupied_count += 1
                confidence = float(np.clip((self.empty_exposure_threshold - exposure_ratio) / (self.empty_exposure_threshold + 1e-5), 0.5, 1.0))

            state_matrix[cell.row][cell.col] = 1 if is_occ else 0

            cell_results.append(CellInspectionResult(
                cell_id=cell.cell_id,
                row=cell.row,
                col=cell.col,
                slot_index=cell.slot_index,
                is_occupied=is_occ,
                exposure_ratio=round(exposure_ratio, 4),
                core_occupancy_ratio=round(occupancy_ratio, 4),
                confidence=round(confidence, 4)
            ))

        elapsed_ms = round((time.perf_counter() - start_t) * 1000.0, 2)

        return MatrixAuditResult(
            rows=r_count,
            cols=c_count,
            total_slots=len(cells),
            occupied_count=occupied_count,
            vacant_count=vacant_count,
            state_matrix=state_matrix,
            cells_detail=cell_results,
            execution_time_ms=elapsed_ms
        )

    @staticmethod
    def compute_matrix_delta(
        state_before: List[List[int]],
        state_after: List[List[int]]
    ) -> MatrixDeltaResult:
        """
        Phân tích chênh lệch trạng thái ma trận trước và sau thao tác của công nhân.
        Delta = State_After - State_Before
        +1: Trả vật vào ô (từ 0 -> 1)
        -1: Mượn vật từ ô (từ 1 -> 0)
         0: Không đổi
        """
        r_len = len(state_before)
        c_len = len(state_before[0]) if r_len > 0 else 0

        delta_matrix: List[List[int]] = []
        borrowed: List[int] = []
        returned: List[int] = []

        slot_idx = 1
        for r in range(r_len):
            row_delta: List[int] = []
            for c in range(c_len):
                d = state_after[r][c] - state_before[r][c]
                row_delta.append(d)
                if d == -1:
                    borrowed.append(slot_idx)
                elif d == 1:
                    returned.append(slot_idx)
                slot_idx += 1
            delta_matrix.append(row_delta)

        # Phân loại giao dịch
        if len(borrowed) == 1 and len(returned) == 0:
            tx_type = "BORROW"
            valid = True
        elif len(borrowed) == 0 and len(returned) == 1:
            tx_type = "RETURN"
            valid = True
        elif len(borrowed) == 0 and len(returned) == 0:
            tx_type = "NO_CHANGE"
            valid = True
        else:
            tx_type = "MULTIPLE_CHANGES_ANOMALY"
            valid = False

        return MatrixDeltaResult(
            delta_matrix=delta_matrix,
            borrowed_slots=borrowed,
            returned_slots=returned,
            is_valid_transaction=valid,
            transaction_type=tx_type
        )
