# Ma trận Truy vết Hai chiều (Bidirectional Traceability Matrix)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `07-traceability` |
| **Phạm vi áp dụng** | Bảng đối soát khép kín giữa Mục tiêu, Ca sử dụng, Yêu cầu, Module, Ca kiểm chứng và Phiếu giao việc |
| **Mã định danh liên quan** | `TRC-MAT-001` |
| **Người chịu trách nhiệm** | Hiền (Chủ trì Đo kiểm) & Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Mục đích tài liệu

Tài liệu này thiết lập liên kết kiểm toán 2 chiều hoàn chỉnh, chứng minh rằng mọi mục tiêu kinh doanh đều được chuyển dịch thành yêu cầu kỹ thuật cụ thể, được hiện thực hóa bởi các module kiến trúc xác định, có ca kiểm thử định lượng nghiệm thu và được giao việc rõ ràng qua các phiếu task độc lập.

---

## 2. Bảng Ma trận Truy vết Toàn diện 2 Chiều

| Mục tiêu (`GOAL`) | Ca sử dụng (`UC`) | Mã Yêu cầu (`REQ`) | Module Thiết kế (`MOD`) | Hợp đồng (`CTR`) | Ca Kiểm chứng (`TC`) | Phiếu Giao việc (`TASK`) |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **`GOAL-001`** (Tự động hóa) | `[UC-001]` | `[REQ-FR-004]` (Servo A5) | `MOD-PLC-MOTION` | `CTR-001` | `[TC-MOV-001]` | `TASK-004` (Tùng) |
| **`GOAL-001`** (Tự động hóa) | `[UC-003]` | `[REQ-FR-003]` (Giỏ vật tư) | `MOD-APP` | `CTR-002` | `[TC-APP-001]` | `TASK-002` (Vũ) |
| **`GOAL-001`** (Tự động hóa) | `[UC-003]` | `[REQ-NFR-001]` (Tốc độ) | `MOD-PLC-MOTION` | `CTR-001` | `[TC-MOV-002]` | `TASK-004` (Tùng) |
| **`GOAL-002`** (Xác thực) | `[UC-002]` | `[REQ-FR-001]` (Nhận diện mặt) | `MOD-AUTH` | `CTR-002` | `[TC-AUTH-001]` | `TASK-003` (Nghị) |
| **`GOAL-002`** (Xác thực) | `[UC-005]`, `[UC-006]` | `[REQ-FR-002]` (Quản trị quyền) | `MOD-DATA`, `MOD-APP` | `CTR-002` | `[TC-AUTH-002]` | `TASK-002` (Vũ) |
| **`GOAL-003`** (Kiểm đếm AI) | `[UC-003]`, `[UC-004]` | `[REQ-FR-006]` (Chiếu sáng buồng) | `MOD-VISION` | `CTR-003` | `[TC-VIS-002]` | `TASK-001` (Vũ) |
| **`GOAL-003`** (Kiểm đếm AI) | `[UC-003]`, `[UC-004]` | `[REQ-FR-007]` (AI Poka-Yoke) | `MOD-VISION` | `CTR-003` | `[TC-VIS-001]` | `TASK-001` (Vũ) |
| **`GOAL-003`** (Kiểm đếm AI) | `[UC-003]` | `[REQ-NFR-003]` (Chống lóa crom) | `MOD-VISION` | `CTR-003` | `[TC-VIS-003]` | `TASK-001` (Vũ) |
| **`GOAL-004`** (An toàn cơ điện)| `[UC-001]`, `[UC-003]` | `[REQ-FR-005]` (Cửa vít me) | `MOD-PLC-DOOR` | `CTR-001` | `[TC-SAF-001]` | `TASK-005` (Tùng) |
| **`GOAL-004`** (An toàn cơ điện)| `[UC-003]` | `[REQ-NFR-004]` (Cấm tự đóng) | `MOD-PLC-DOOR` | `CTR-001` | `[TC-SAF-001]` | `TASK-005` (Tùng) |
| **`GOAL-004`** (An toàn cơ điện)| `[UC-001]`, `[UC-008]` | `[REQ-FR-010]` (E-STOP & Home) | `MOD-PLC-SAFETY` | `CTR-001` | `[TC-SAF-002]` | `TASK-006` (Tùng) |
| **`GOAL-004`** (An toàn cơ điện)| `[UC-008]` | `[REQ-NFR-002]` (Giữ tải phanh) | `MOD-PLC-SAFETY` | `CTR-001` | `[TC-SAF-003]` | `TASK-004` (Tùng) |
| **`GOAL-005`** (Phương án A) | `[UC-007]` | `[REQ-FR-008]` (Cách ly sai lệch)| `MOD-APP`, `MOD-PLC-MOTION` | `CTR-001`, `CTR-004` | `[TC-EXC-001]` | `TASK-002` (Vũ), `TASK-004` (Tùng) |
| **`GOAL-005`** (Phương án A) | `[UC-007]` | `[REQ-FR-009]` (Quản đốc duyệt)| `MOD-APP`, `MOD-DATA` | `CTR-004` | `[TC-EXC-002]` | `TASK-002` (Vũ) |
| **`GOAL-001`** / **`GOAL-005`**| Toàn bộ | `[REQ-NFR-005]` (Idempotency) | `MOD-COMM` | `CTR-001` | `[TC-COMM-001]` | `TASK-007` (Vũ, Tùng) |

---

## 3. Kết luận Đối soát Truy vết

1. **Tỷ lệ bao phủ Mục tiêu $\rightarrow$ Yêu cầu:** $100\%$ ($5/5$ Mục tiêu cốt lõi sinh ra $15$ yêu cầu cụ thể).
2. **Tỷ lệ bao phủ Yêu cầu $\rightarrow$ Thiết kế Module:** $100\%$ ($15/15$ Yêu cầu có module và hợp đồng giao tiếp tương ứng).
3. **Tỷ lệ bao phủ Yêu cầu $\rightarrow$ Ca kiểm chứng:** $100\%$ ($15/15$ Yêu cầu đều có ca thử nghiệm thu độc lập với tiêu chí pass/fail định lượng).
4. **Tỷ lệ phân bổ Gói việc:** $100\%$ các module và luồng an toàn đều có phiếu giao việc `TASK-xxx` với người chịu trách nhiệm xác định.
