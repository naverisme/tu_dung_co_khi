"""Core Data Models and Type Definitions.

Strictly implements the 3-Gatekeeper Inspection Pipeline:
- Gate 1: Tray Color Density (exposure >= 90% -> VACANT)
- Gate 2: AI Identity Search (Unknown Object -> 101, Wrong Tray -> 102)
- Gate 3: Geometric Seating & Size Fit (Wrong Slot Size -> 103, Tilted -> 104, Seated -> OCCUPIED)
"""

from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import Dict, List, Optional, Tuple, Any
import time


class SlotState(str, Enum):
    """Trạng thái phán quyết cho từng hốc rãnh phay xốp."""
    OCCUPIED = "OCCUPIED"                  # Hợp lệ: Nằm lọt lòng, đúng kích thước, đúng chủng loại
    VACANT = "VACANT"                      # Rãnh trống hoàn toàn: >= 90% màu Neon lộ ra (Đang mượn)
    TILTED_MISALIGNED = "TILTED"           # Kênh xốp / Đặt lệch / Gác chéo bờ xốp đen (Mã lỗi 104)
    WRONG_SLOT_SIZE = "WRONG_SLOT_SIZE"    # Thuộc khay này nhưng cắm nhầm cỡ hở đuôi (Mã lỗi 103)
    WRONG_TRAY = "WRONG_TRAY"              # Dụng cụ thuộc khay tầng khác cắm vào đây (Mã lỗi 102)
    UNKNOWN_OBJECT = "UNKNOWN_OBJECT"      # Vật lạ / Đồ giả chưa từng đăng ký trong kho (Mã lỗi 101)


class SystemVerdict(str, Enum):
    """Phán quyết tối thượng của toàn bộ khay."""
    PASS = "PASS"                          # 100% hốc đạt chuẩn -> Cho phép đóng cửa tủ
    FAIL = "FAIL"                          # Có ít nhất 1 hốc vi phạm -> Khóa chặt cửa Vitme


class ModbusErrorCode(IntEnum):
    """Bảng mã lỗi Modbus TCP chuẩn công nghiệp (Register 30002)."""
    NORMAL_OK = 0                          # Hoạt động bình thường / PASS
    UNKNOWN_OBJECT = 101                   # Phát hiện vật lạ chưa đăng ký
    WRONG_TRAY = 102                       # Dụng cụ để nhầm khay
    WRONG_SLOT_SIZE = 103                  # Cắm nhầm kích cỡ dao (hở đuôi hốc rãnh)
    TILTED_MISALIGNED = 104                # Dụng cụ bị kênh xốp / đặt lệch


@dataclass
class ColorDensityMetrics:
    """Số liệu đo lường Mật độ màu khay cho một hốc rãnh."""
    exposed_ratio: float                   # Tỷ lệ màu đáy Neon lộ ra (S_exposed / S_nominal)
    is_empty: bool                         # True nếu exposed_ratio >= 0.90 (90%)
    is_tilted: bool                        # True nếu kênh xốp hoặc đè lên bờ xốp đen
    tail_exposed_ratio: float = 0.0        # Tỷ lệ màu hở ở 30% đuôi rãnh (soi sai cỡ)
    size_matched: bool = True              # True nếu tail_exposed_ratio <= 0.10 (10%)


@dataclass
class GeometricMetrics:
    """Số liệu đo đạc trắc địa hình học xác định (Deterministic Ground Truth)."""
    length_px: float = 0.0                 # Chiều dài cực đại (Bounding Box xoay / minAreaRect)
    width_px: float = 0.0                  # Chiều rộng cực tiểu (Bounding Box xoay)
    length_norm: float = 0.0               # Chiều dài chuẩn hóa (length_px / tray_height)
    width_norm: float = 0.0                # Chiều rộng chuẩn hóa (width_px / tray_width)
    aspect_ratio: float = 0.0              # Tỷ số chiều dài / chiều rộng (L / W)
    area_px: float = 0.0                   # Diện tích thực của contour vật thể
    solidity: float = 0.0                  # Tỷ số diện tích lồi (Area / Convex Hull Area)
    extent: float = 0.0                    # Tỷ số lấp đầy hộp bao (Area / Bounding Box Area)
    compactness: float = 0.0               # Độ nén đẳng chu vi (4 * pi * Area / Perimeter^2)
    asymmetry_ratio: float = 0.0           # Tỷ số bất đối xứng khối lượng đầu - đuôi (Top / Bottom)
    euler_holes: int = 0                   # Số lỗ rỗng topo khép kín bên trong (Tròng = 1, Miệng = 0)
    hu_moments: List[float] = field(default_factory=list) # 7 bất biến mô-men Hu log-scale


@dataclass
class ToolIdentityMetrics:
    """Số liệu nhận diện danh tính qua Vector đặc trưng AI và Chân lý hình học."""
    matched_sku: Optional[str] = None      # Mã SKU khớp nhất trong toàn bộ CSDL
    matched_name: str = ""                 # Tên dụng cụ khớp nhất
    similarity_score: float = 0.0          # Độ tương đồng tổng hợp [0.0 .. 1.0]
    geometric_similarity: float = 0.0      # Độ tương đồng hình học xác định [0.0 .. 1.0]
    ai_similarity: float = 0.0             # Độ tương đồng vector đặc trưng AI [0.0 .. 1.0]
    geometric_metrics: Optional[GeometricMetrics] = None # Bộ số đo hình học đo được
    is_registered: bool = False            # True nếu similarity_score >= ngưỡng quy định
    belongs_to_this_tray: bool = False     # True nếu SKU thuộc danh mục của khay này


@dataclass
class SlotInspectionResult:
    """Kết quả kiểm định hợp nhất cho một hốc rãnh đơn lẻ."""
    slot_index: int
    expected_sku: str
    state: SlotState
    color_metrics: ColorDensityMetrics
    identity_metrics: Optional[ToolIdentityMetrics] = None
    slot_verdict: SystemVerdict = SystemVerdict.PASS
    error_message: str = ""

    # So khớp Viền Hốc vs Viền Vật (Contour Fitting & Tolerance Band Analysis)
    containment_ratio: float = 1.0       # Tỷ lệ viền vật lọt trong lòng viền hốc [0..1]
    spillover_ratio: float = 0.0         # Tỷ lệ viền vật tràn ra ngoài bờ xốp đen [0..1]
    max_spillover_px: float = 0.0        # Độ nhô tràn ra ngoài bờ rãnh cực đại (pixel)
    tilt_angle_deg: float = 0.0          # Góc nghiêng đo được của trục chính dụng cụ (độ)
    in_band_ratio: float = 1.0           # Tỷ lệ viền lọt hành lang dung sai +/- 2mm (Tolerance Band)
    band_match_score: float = 1.0        # Điểm tương đồng dung sai hình học tổng hợp
    feedback_tier: str = "GREEN_PASS"    # GREEN_PASS, YELLOW_WARNING, RED_CRITICAL
    pocket_contour: Optional[List[List[int]]] = None # Đa giác viền hốc chuẩn
    tool_contour: Optional[List[List[int]]] = None   # Đa giác viền ngoài dụng cụ thực tế

    @property
    def is_valid(self) -> bool:
        return self.state in [SlotState.OCCUPIED, SlotState.VACANT]


class ViolationSeverity(str, Enum):
    """Phân cấp tính chất mức độ nghiêm trọng của sai lệch."""
    NORMAL = "NORMAL"                                      # Bình thường, 100% hợp lệ
    WARNING_TRACE_ONLY = "WARNING_TRACE_ONLY"              # Sai lệch quản lý (thiếu đồ, nhầm cỡ): KHÔNG khóa cửa vitme, chỉ ghi sổ cái
    CRITICAL_COLLISION_HAZARD = "CRITICAL_COLLISION_HAZARD"# Nguy cơ va quẹt cơ học (kênh xốp > 25 độ, FOD mép khay): Tạm dừng quay trục chính tủ xoay


@dataclass
class OperatorContext:
    """Ngữ cảnh định danh của nhân sự thao tác tủ."""
    user_id: str = "EMP_SYSTEM"
    user_name: str = "Hệ Thống Tự Động"
    action_intent: str = "ROUTINE_AUDIT"
    timestamp: float = field(default_factory=time.time)


@dataclass
class ForensicLogRecord:
    """Hồ sơ bằng chứng bất thường phục vụ giám định pháp chứng công nghiệp."""
    ticket_id: str
    user_id: str
    user_name: str
    tray_id: str
    slot_index: int
    violation_code: int
    violation_name: str
    severity: ViolationSeverity
    description: str
    tail_exposed_ratio: float = 0.0
    measured_length_px: float = 0.0
    geometric_similarity: float = 0.0
    ai_similarity: float = 0.0
    tilt_angle_deg: float = 0.0
    before_photo_url: str = ""
    after_photo_url: str = ""
    timestamp: str = field(default_factory=lambda: time.strftime("%Y-%m-%d %H:%M:%S"))


@dataclass
class InspectionRequest:
    """Yêu cầu kiểm định đầu vào chuẩn hóa gửi tới Bộ Lõi (The Core Engine)."""
    raw_image_bgr: Any                                     # np.ndarray hoặc đường dẫn tệp ảnh
    tray_id: str = "khay_co_le_8_19mm"
    operator: OperatorContext = field(default_factory=OperatorContext)
    custom_corners: Optional[List[List[int]]] = None
    custom_slots: Optional[List[Dict[str, Any]]] = None
    orientation: Optional[str] = "vertical"
    expected_slot_count: Optional[int] = None


@dataclass
class TrayAuditResult:
    """Kết quả kiểm định tổng thể của toàn bộ khay."""
    tray_id: str
    frame_id: str
    verdict: SystemVerdict
    
    # 3 Tiêu Chí Vàng
    criterion_1_position_ok: bool          # Không hốc nào bị kênh xốp hoặc cắm nhầm cỡ
    criterion_2_quantity_ok: bool          # N_occupied + N_vacant == N_nominal
    criterion_3_identity_ok: bool          # Không có vật lạ và không nhầm khay
    
    # Số liệu định lượng
    nominal_capacity: int
    detected_occupied: int
    detected_vacant: int
    invalid_count: int
    
    slots_detail: List[SlotInspectionResult] = field(default_factory=list)
    
    # Tín hiệu PLC Modbus & Phân cấp An toàn (Nguyên tắc: KHÔNG khóa cửa vitme cho lỗi quản lý)
    modbus_close_door_allowed: bool = True  # Coil 00003: Luôn = 1 cho phép đóng cửa vitme để truy vết
    carousel_rotation_allowed: bool = True  # Khóa lệnh quay trục chính tủ xoay nếu có nguy cơ va quẹt cơ học
    violation_severity: ViolationSeverity = ViolationSeverity.NORMAL
    modbus_error_code: int = 0              # Register 30002: Mã lỗi ModbusErrorCode (0, 101, 102, 103, 104)
    forensic_logs: List[ForensicLogRecord] = field(default_factory=list)
    status_message: str = ""
    execution_time_ms: float = 0.0


@dataclass
class SlotProfile:
    """Hồ sơ định danh cấu hình của một hốc rãnh trên khay."""
    slot_index: int
    expected_sku: str
    polygon_coords: List[Tuple[int, int]]  # Tọa độ đỉnh rãnh [(x, y), ...]
    nominal_area_px: int
    empty_threshold_ratio: float = 0.90    # Mặc định >= 90% lộ màu là rãnh trống
    max_occupied_exposure: float = 0.20    # Mặc định <= 20% là có vật lọt lòng
    max_tail_exposure: float = 0.10        # Mặc định hở đuôi <= 10% là đúng cỡ
    master_embedding: Optional[List[float]] = None

