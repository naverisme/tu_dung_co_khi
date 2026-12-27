# Đặc tả Quy trình Nghiệp vụ (`src/tang_2_logic_va_thi_giac/quy_trinh/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Bao bọc lõi kiểm định và phần cứng bằng 3 máy trạng thái nghiệp vụ tách biệt: **W1 Mượn/Trả**, **W2 Setup & Hiệu chỉnh**, **W3 Ngoại lệ & Giải tỏa**.
- **Ranh giới:** Chỉ tầng này được quyền nối các module lõi (Tầng 1, Thị giác, Tầng 3) thành quy trình hoàn chỉnh.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **W1 (`Operational Session FSM`):** bám chặt bảng `active_sessions (lock_id = 1)` — tối đa **1 phiên mở tủ duy nhất**.
- **W2 (`Setup Workflow`):** vòng đời phiên bản `MAINTENANCE_MODE → DRAFT → DRY-RUN → VERIFIED → PUBLISH vN → ARCHIVED` (hoặc `ROLLBACK`).
- **W3 (`Discrepancy Workflow`):** `OPEN → RESOLVED` gắn bắt buộc `resolved_by_user_id`, `resolution_code`, `resolution_note`.

## 3. Logic Cốt lõi
1. **Phục hồi sập nguồn (`BOOT_RECOVERY`):** sập trước khi mở cửa → tự hủy phiên treo về `IDLE`; sập sau khi cửa đã mở → khóa `LOCKED_DISCREPANCY` + tạo phiếu `POWER_LOSS_MID_SESSION`.
2. **Thử lại có giới hạn:** `Retry-Once` đúng 1 lần khi mờ ảnh/mất tag; `SELF_FIX_LOOP ≤ 2` lượt chỉ cho lỗi `MECHANICAL_HAZARD` / `FOD_DETECTED`.
3. **Không cho tự sửa kín gian lận:** `MATERIAL_SPOOF_SUSPECTED` và `UNDECLARED_SWAP` bắt buộc đẩy phiếu `W3` giữ nguyên ảnh bằng chứng.

## 4. Quy trình Hoạt động
```mermaid
stateDiagram-v2
    [*] --> BOOT_RECOVERY
    BOOT_RECOVERY --> IDLE : "Chua mo cua"
    BOOT_RECOVERY --> LOCKED : "Sap nguon khi cua da mo"
    IDLE --> AUTH : "RFID + PIN"
    AUTH --> PRE_OPEN : "Xoay khay + Chup BEFORE"
    PRE_OPEN --> DOOR_OPEN : "OK"
    DOOR_OPEN --> POST_CHECK : "Dong cua + Z-Beam thong"
    POST_CHECK --> PASS : "Chot so + PLC xoay"
    POST_CHECK --> SELF_FIX : "HAZARD/FOD (<= 2)"
    SELF_FIX --> DOOR_OPEN : "Mo lai sua"
    POST_CHECK --> LOCKED : "SPOOF/SWAP/Het luot"
    PASS --> IDLE : "Auto-Logout 3s"
    LOCKED --> IDLE : "Supervisor giai toa"
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E401` | Đã có người khác giữ `lock_id = 1` | Từ chối phiên thứ 2 |
| `E402` | Mở cửa quá `120s` | Đèn vàng + còi nhắc nhở |
| `E409` | Mất điện giữa lúc cửa đang mở | Khóa khay khi bật lại, chờ kiểm kê |
| `E304` | Supervisor tự duyệt lỗi của mình | Chặn `403 FORBIDDEN` |

## 6. Cấu trúc File & Kiểm chứng
- `__init__.py` — khung mở rộng cho Giai đoạn 3 ([LO_TRINH.md](../../../docs/LO_TRINH.md)).
- Tài liệu chi tiết: [quy_trinh_muon_tra_va_loi.md](../../../docs/02_tang_2_logic_va_thi_giac/quy_trinh_muon_tra_va_loi.md).
