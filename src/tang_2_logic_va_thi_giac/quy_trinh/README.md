# Đặc tả Quy trình Nghiệp vụ (`src/tang_2_logic_va_thi_giac/quy_trinh/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Bao bọc lõi kiểm định và phần cứng bằng 5 quy trình nghiệp vụ tách biệt: **W1 Mượn/Trả (`Session FSM`)**, **W2 Cài đặt & Hiệu chỉnh (`Setup`)**, **W3 Ngoại lệ & Giải tỏa (`Discrepancy`)**, **W4 Nhập hàng / Xuất hủy / Kiểm kê (`Inventory`)**, và **W5 Vòng đời Người dùng (`User Lifecycle`)**.
- **Ranh giới:** Chỉ phân hệ này được phép nối Tầng 1 (`plc/`, `camera/`, `xac_thuc_the/`), Thị giác (`thi_giac_do_vat/`) và Tầng 3 (`ledger.py`, `bao_mat/`, `bang_chung/`) thành giao dịch hoàn chỉnh.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **W1 (`active_sessions`):** khóa cứng ở mức SQLite với `lock_id = 1` — tối đa **1 phiên mở tủ duy nhất** (dùng chung cho cả `W1` và `W4`). Mọi chuyển trạng thái ghi kèm `deadline_utc` và `retry_fix_count`.
- **W2 (`tray_profile_versions`):** vòng đời `MAINTENANCE_MODE → DRAFT → DRY-RUN → VERIFIED → PUBLISH vN → ARCHIVED` (hoặc `ROLLBACK` về `v(N-1)`).
- **W3 (`discrepancies`):** hành động giải tỏa khớp `CustodyLedgerV2`: `ACCEPT_OBSERVED_STATE`, `KEEP_LEDGER_STATE`, `MARK_LOST` kèm `supervisor_id` và `note` không rỗng.
- **W4 (`RESTOCK`, `SCRAP_REMOVE`, `CYCLE_COUNT`):** bắt buộc `SUPERVISOR`/`ADMIN`, `Re-Auth (60s)`, `127.0.0.1`, và kiểm kê lệch sinh phiếu `W3` (không tự xóa nợ).
- **W5 (`users`, `auth_sessions`):** `ONBOARD → ACTIVE → SUSPENDED → OFFBOARDED`, khóa `Zero Hard-Delete` và `LAST_ADMIN_GUARD`.

## 3. Logic Cốt lõi

### A. Ma trận Chuyển trạng thái W1 (`Operational Session FSM`)
| Trạng thái hiện tại | Sự kiện | Điều kiện bảo vệ (Guard) | Trạng thái tiếp theo | Hành động nguyên tử / Timeout |
| :--- | :--- | :--- | :--- | :--- |
| `BOOT_RECOVERY` | Khởi động app | Không có dòng `active_sessions` hoặc trạng thái chưa mở cửa | `IDLE` | Xóa phiên treo (nếu có), ghi `audit_logs(SESSION_ABORTED_ON_BOOT)` |
| `BOOT_RECOVERY` | Khởi động app | Trạng thái ∈ `{DOOR_OPEN, DOOR_TIMEOUT, POST_CAPTURE, VISION_RECONCILE, SELF_FIX_LOOP}` | `LOCKED_DISCREPANCY` | Khóa khay, sinh phiếu `POWER_LOSS_MID_SESSION` gắn `culprit_user_id` |
| `IDLE` | `RFID_PIN_OK` | `E-Stop=1`, `PLC_READY=1`, `disk_free>=10%`, `Local-Only` | `AUTHENTICATED` | Cấp phiên `45s` idle |
| `AUTHENTICATED` | `CANCEL` / `TIMEOUT_45S` | Chưa gửi `MOVE_TRAY` | `IDLE` | Thu hồi phiên |
| `AUTHENTICATED` | `SELECT_TRAY` | `trays.status == 'ACTIVE'`, user đủ quyền nhóm đồ | `POSITIONING_TRAY` | `INSERT active_sessions(lock_id=1)`, gửi `MOVE_TRAY` |
| `POSITIONING_TRAY` | `TRAY_ARRIVED` | `DI5=1`, `IR0==target`, `IR3==CMD_SEQ`, `IR4==COMPLETED` | `PRE_OPEN_CHECK` | Bật LED, chụp `BEFORE` (`Retry-Once` nếu mờ) |
| `POSITIONING_TRAY` | `PLC_FAULT` / `TIMEOUT` | Lỗi cơ khí hoặc quá `15s` | `IDLE` | Xóa `active_sessions`, ghi log lỗi `E205`/`E203` |
| `PRE_OPEN_CHECK` | `BEFORE_OK` | Đủ 4 AprilTag, `quality_ok=True`, khớp sổ cái | `DOOR_OPEN` | Lưu `BEFORE` SHA-256, nhả chốt cửa (`timeout 120s`) |
| `PRE_OPEN_CHECK` | `BEFORE_MISMATCH` | Lệch trước mở hoặc lỗi camera sau `Retry-Once` | `LOCKED_DISCREPANCY` | Sinh `PRE_OPEN_DISCREPANCY`/`REVIEW_REQUIRED`, không đổ oan người mới |
| `DOOR_OPEN` | `TIMEOUT_120S` | `DOOR_CLOSED_SW == 0` | `DOOR_TIMEOUT` | Bật đèn vàng + còi nhắc |
| `DOOR_OPEN` / `DOOR_TIMEOUT` | `DOOR_CLOSED_SAFE` | `DOOR_CLOSED_SW == 1` AND `THRU_BEAM_Z_CLEAR == 1` | `POST_CAPTURE` | Bật LED, xả buffer, chụp `AFTER` (`Retry-Once`) |
| `POST_CAPTURE` | `CAPTURE_OK` | Đủ 4 AprilTag, `quality_ok=True` | `VISION_RECONCILE` | Chạy `thi_giac_do_vat/` + `reconcile_slot_transaction` |
| `VISION_RECONCILE` | `PASS` | Không lỗi an toàn/vật liệu/đối soát | `COMMIT_PASS` | 1 transaction SQLite (`ledger + audit + clear lock`), Readback + `COIL_ALLOW_ROTATION=1` |
| `VISION_RECONCILE` | `HAZARD` / `FOD` | `retry_fix_count < 2` | `SELF_FIX_LOOP` | Tăng `retry_fix_count`, tô vòng đỏ hốc lỗi, mở lại cửa |
| `VISION_RECONCILE` | `SPOOF`/`SWAP`/`REVIEW`/Hết lượt | `retry_fix_count >= 2` hoặc lỗi không cho tự sửa | `LOCKED_DISCREPANCY` | Giữ ảnh `INCIDENT_180D`, sinh phiếu W3, khóa xoay PLC |
| `SELF_FIX_LOOP` | `OPEN_TO_FIX` | Người dùng xác nhận sửa tại tủ | `DOOR_OPEN` | Nhả chốt cửa đặt lại đồ |
| `COMMIT_PASS` | `AUTO_LOGOUT_3S` | Sau 3s hiển thị xác nhận | `IDLE` | Đăng xuất phiên `KIOSK_LOCAL` |
| `LOCKED_DISCREPANCY` | `SUPERVISOR_RESOLVE` | `Re-Auth` hợp lệ AND `actor != culprit` | `IDLE` | Cập nhật sổ cái, mở khóa khay, ghi `audit_logs` |

### B. Thứ tự Phủ quyết Đối soát 6 Bước (khớp tuyệt đối `reconciliation.py`)
1. `MECHANICAL_HAZARD` (`carousel_rotation_allowed = False`, `commit = False`).
2. `FOD_DETECTED` (`carousel_rotation_allowed = False`, `commit = False`).
3. `REVIEW_REQUIRED` (ảnh mờ / mất tag / lơ lửng vùng trễ, `carousel_rotation_allowed = False`).
4. `PRE_OPEN_DISCREPANCY` (sổ cái không khớp ảnh `BEFORE`, `commit = False`, không đổ oan người mới).
5. `UNDECLARED_SWAP_DETECTED` / `QUANTITY_MISMATCH` (so khớp trực tiếp `before-vs-after` trên hốc tĩnh `≠ VACANT` hoặc lệch ý định `DECLARED`).
6. `MATERIAL_SPOOF_SUSPECTED` (Tầng 2 phủ quyết vật giả — không bao giờ đè lên bước 1–3) → ngược lại trả `PASS` (`commit = True`, `carousel_rotation_allowed = True`).

### C. Cổng Kiểm duyệt W2 (`Setup`) & Hợp đồng W3 (`Discrepancy`)
- **W2 `DRY-RUN` bắt buộc đạt đủ 4 tiêu chí trước khi chuyển `VERIFIED`:**
  1. `reprojection_error_px <= 2.0` (ngưỡng cứng trong `geometry.py`, mục tiêu thực địa `<= 1.0 px`).
  2. Ảnh khay rỗng: `0` báo lỗi giả (`VACANT` toàn bộ, `0` FOD).
  3. Ảnh khay đủ đồ: `100%` hốc đúng `OCCUPIED`, `0` báo động tràn viền.
  4. Ảnh thử đặt kênh/vật giả: bắt đúng `MECHANICAL_HAZARD` / `MATERIAL_SPOOF_SUSPECTED`.
- **W3:** Cấm tự duyệt lỗi (`actor_id != culprit_id`), bắt buộc `note` không rỗng, mọi thao tác ghi `before_json → after_json` vào `audit_logs`.

## 4. Quy trình Hoạt động
```mermaid
stateDiagram-v2
    [*] --> BOOT_RECOVERY
    BOOT_RECOVERY --> IDLE : "Chua mo cua"
    BOOT_RECOVERY --> LOCKED : "Sap nguon khi cua da mo"
    IDLE --> AUTH : "RFID + PIN"
    AUTH --> POS : "Chon khay"
    POS --> PRE_OPEN : "ACK_SEQ + IN_POS"
    PRE_OPEN --> DOOR_OPEN : "BEFORE OK"
    DOOR_OPEN --> DOOR_TIMEOUT : "Qua 120s"
    DOOR_TIMEOUT --> POST_CHECK : "Dong cua + Z-Beam"
    DOOR_OPEN --> POST_CHECK : "Dong cua + Z-Beam"
    POST_CHECK --> PASS : "Chot so ACID + PLC xoay"
    POST_CHECK --> SELF_FIX : "HAZARD/FOD (< 2 luot)"
    SELF_FIX --> DOOR_OPEN : "Mo lai sua"
    POST_CHECK --> LOCKED : "SPOOF/SWAP/REVIEW/Het luot"
    PASS --> IDLE : "Auto-Logout 3s"
    LOCKED --> IDLE : "Supervisor giai toa"
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E401` | Đã có người khác giữ `lock_id = 1` | Từ chối phiên thứ 2 |
| `E402` | Mở cửa quá `120s` | Đèn vàng + còi nhắc, giữ khóa phiên |
| `E409` | Mất điện khi cửa đã mở | Khóa khay khi bật lại, chờ Supervisor kiểm kê |
| `E304` | Supervisor tự duyệt lỗi chính mình | Chặn `403 FORBIDDEN` |

## 6. Cấu trúc File & Kiểm chứng
- `__init__.py` — khung triển khai Giai đoạn 3 ([LO_TRINH.md](../../../docs/LO_TRINH.md)).
- Mã đối soát đã chạy thật: [`../reconciliation.py`](../reconciliation.py) · Tài liệu tổng: [quy_trinh_muon_tra_va_loi.md](../../../docs/02_tang_2_logic_va_thi_giac/quy_trinh_muon_tra_va_loi.md).
- Đặc tả con mức phát triển: [`dac_ta_w1_session_fsm.md`](dac_ta_w1_session_fsm.md) (`TC-W1-01..10`) · [`dac_ta_w2_setup_va_w3_ngoai_le.md`](dac_ta_w2_setup_va_w3_ngoai_le.md) (`TC-W2-01..06`, `TC-W3-01..06`) · [`dac_ta_w4_nhap_hang_va_kiem_ke.md`](dac_ta_w4_nhap_hang_va_kiem_ke.md) (`TC-W4-01..08`) · [`dac_ta_w5_quan_ly_nguoi_dung.md`](dac_ta_w5_quan_ly_nguoi_dung.md) (`TC-W5-01..08`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`muon_tra/`](muon_tra/README.md) — Quy trình mượn và trả dụng cụ hàng ngày cho công nhân.
- [`nhap_xuat_vat_tu/`](nhap_xuat_vat_tu/README.md) — Quy trình nhập vật tư bổ sung và xuất hủy dụng cụ hỏng/mòn.
- [`kiem_ke/`](kiem_ke/README.md) — Quy trình kiểm kê định kỳ/đột xuất và ghi nhận chênh lệch tồn kho.
- [`quan_ly_nguoi_dung/`](quan_ly_nguoi_dung/README.md) — Quy trình thêm người, cấp/đổi thẻ, phân nhóm đồ, tạm khóa và nghỉ việc.
- [`cai_dat_khay/`](cai_dat_khay/README.md) — Quy trình bật bảo trì, hiệu chỉnh khay mới, chạy thử và phát hành/quay lui.
- [`xu_ly_sai_lech/`](xu_ly_sai_lech/README.md) — Quy trình khóa khay, hàng đợi sự cố, đối chiếu bằng chứng và giải tỏa.
