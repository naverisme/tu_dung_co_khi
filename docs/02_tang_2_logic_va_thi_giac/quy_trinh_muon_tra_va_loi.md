# Tầng 2 — Lý thuyết Trạng thái, Quy trình Mượn/Trả & Xử lý Lỗi

Đây là tài liệu chuẩn cho quy trình vận hành hàng ngày (`W1 — Operational Session FSM`) và xử lý ngoại lệ (`W3 — Custody & Discrepancy`).

---

## 1. Lý thuyết Quản lý Phiên (Session Principles)

1. **Khóa 1 phiên duy nhất (Single-Flight Lock):** Toàn tủ chỉ cho phép tối đa **1 người thao tác tại 1 thời điểm**, khóa cứng ở mức cơ sở dữ liệu bằng `active_sessions (lock_id INTEGER PRIMARY KEY CHECK (lock_id = 1))`.
2. **Bảo toàn 3 chiều (3-Way Conservation):** Mỗi lần mở/đóng cửa bắt buộc kiểm chứng chuỗi `Sổ cái (Ledger) ↔ Ảnh trước khi mở (Before) ↔ Ảnh sau khi đóng (After)`. Không bao giờ tin mỗi ảnh cuối cùng.
3. **Phục hồi an toàn sau sập nguồn (`BOOT_RECOVERY`):**
   - Sập nguồn khi **cửa chưa từng mở** (`AUTHENTICATED`, `POSITIONING_TRAY`, `PRE_OPEN_CHECK`) → xóa phiên treo, ghi `audit_logs`, tự về `IDLE`.
   - Sập nguồn khi **cửa đã từng mở** (`DOOR_OPEN`, `POST_CAPTURE`, `VISION`, `SELF_FIX_LOOP`) → **tuyệt đối không tự về `IDLE`**. Tự khóa khay `LOCKED_DISCREPANCY`, tạo phiếu `POWER_LOSS_MID_SESSION` gắn `culprit_user_id`, chờ Supervisor kiểm kê thực tế.

---

## 2. Sơ đồ Máy trạng thái `Operational Session FSM`

```mermaid
stateDiagram-v2
    [*] --> BOOT_RECOVERY
    BOOT_RECOVERY --> IDLE : "Khong co phien treo hoac cua chua mo"
    BOOT_RECOVERY --> LOCKED_DISCREPANCY : "Sap nguon khi cua da mo"

    IDLE --> AUTHENTICATED : "RFID + PIN hop le (tai tu)"
    AUTHENTICATED --> IDLE : "Huy hoac qua 45s"
    AUTHENTICATED --> POSITIONING_TRAY : "Chon khay / mon do"

    POSITIONING_TRAY --> PRE_OPEN_CHECK : "PLC dung vi tri + khop ACK_SEQ"
    POSITIONING_TRAY --> IDLE : "Loi PLC / Timeout xoay"

    PRE_OPEN_CHECK --> DOOR_OPEN : "Chup BEFORE OK -> Nha chot cua"
    PRE_OPEN_CHECK --> LOCKED_DISCREPANCY : "Lech BEFORE / Hong camera sau Retry-Once"

    DOOR_OPEN --> POST_CAPTURE : "Cua dong + Tia Z-Beam thong"
    DOOR_OPEN --> DOOR_TIMEOUT : "Mo cua qua 120s"
    DOOR_TIMEOUT --> POST_CAPTURE : "Cong nhan dong cua lai"

    POST_CAPTURE --> VISION_RECONCILE : "Chup AFTER OK (Retry-Once neu mo)"
    POST_CAPTURE --> LOCKED_DISCREPANCY : "Anh mo / Mat AprilTag sau Retry-Once"

    VISION_RECONCILE --> COMMIT_PASS : "PASS - Ghi so + PLC xoay"
    VISION_RECONCILE --> SELF_FIX_LOOP : "HAZARD hoac FOD (luot <= 2)"
    VISION_RECONCILE --> LOCKED_DISCREPANCY : "SPOOF / SWAP / REVIEW / Het luot"

    SELF_FIX_LOOP --> DOOR_OPEN : "Mo lai cua dat lai do"
    COMMIT_PASS --> IDLE : "Auto-Logout sau 3s"
    LOCKED_DISCREPANCY --> IDLE : "Supervisor giai toa (Re-Auth)"
```

---

## 3. Quy trình Mượn & Quy trình Trả (Bước-một-bước)

### A. Quy trình Mượn dụng cụ (`BORROW`)
1. Công nhân quẹt thẻ **RFID + PIN** tại màn hình tủ (`IDLE → AUTHENTICATED`, hạn thao tác `45s`).
2. Chọn dụng cụ thuộc nhóm được cấp phép → kiểm tra `trays.status == 'ACTIVE'`.
3. Tạo dòng khóa `active_sessions (lock_id=1)` và gửi `MOVE_TRAY` xuống PLC → chờ `ACK_CMD_SEQ` + `TRAY_IN_POSITION`.
4. Chụp **`BEFORE`** (đồng bộ đèn LED) → đối chiếu với sổ cái `Ledger`:
   - Nếu khớp → lưu `evidence_files(BEFORE)` → mở chốt cửa (`DOOR_OPEN`, hạn `120s`).
   - Nếu thiếu/thừa đồ so với sổ cái ngay trước khi mở → ghi `PRE_OPEN_DISCREPANCY` (không đổ oan cho người đang mượn!).
5. Công nhân lấy đồ → đóng cửa (`DOOR_CLOSED_SW == 1` và `THRU_BEAM_Z_CLEAR == 1`).
6. Chụp **`AFTER`** → chạy Tầng 1 Hình học (phát hiện đồ bị mất, tràn viền, dị vật, đổi tráo trên hốc tĩnh).
7. Đối soát bảo toàn: hốc bị lấy đi hợp lệ chuyển `OCCUPIED → VACANT`, ghi `holder_user_id` trong 1 SQLite transaction duy nhất → bật `COIL_ALLOW_ROTATION=1` (sau Readback) → hiện xác nhận 3s → **tự đăng xuất**.

### B. Quy trình Trả dụng cụ (`RETURN`)
1–5. Giống bước 1–5 của quy trình Mượn (hệ thống liệt kê đúng các khay/hốc của món đồ công nhân đang giữ).
6. Chụp **`AFTER`** → chạy:
   - **Tầng 1 Hình học:** kiểm tra tồn tại, tràn viền (`MECHANICAL_HAZARD`), dị vật (`FOD`), và đổi tráo trực tiếp trên các hốc tĩnh.
   - **Tầng 2 AI Vật liệu (`ONNX INT8`):** **chỉ chạy trên hốc vừa có vật mới trả vào (`VACANT → OCCUPIED`) hoặc nghi đổi tráo** để phủ quyết vật giả (`MATERIAL_SPOOF_SUSPECTED`).
7. Nếu `PASS`: chuyển `VACANT → OCCUPIED`, xóa `holder_user_id`, ghi `transactions` + `audit_logs` nguyên tử → cho phép xoay PLC → tự đăng xuất.

---

## 4. Thứ tự Phủ quyết Đối soát 6 Bước (khớp tuyệt đối `reconciliation.py`)

Khi `VISION_RECONCILE` chạy `reconcile_slot_transaction(...)`, quyết định tuân theo đúng thứ bậc sau (dừng ngay tại bước đầu tiên vi phạm):
1. **`MECHANICAL_HAZARD`** (`carousel_rotation_allowed = False`, `ledger_committed = False`).
2. **`FOD_DETECTED`** (`carousel_rotation_allowed = False`, `ledger_committed = False`).
3. **`REVIEW_REQUIRED`** — `quality_ok == False` hoặc có hốc vùng trễ / `AUTO_DETECT` chưa xác thực (`carousel_rotation_allowed = False`).
4. **`PRE_OPEN_DISCREPANCY`** — sổ cái không khớp ảnh `BEFORE` (`ledger_committed = False`, không đổ oan người mới).
5. **`UNDECLARED_SWAP_DETECTED` / `QUANTITY_MISMATCH`** — hốc tĩnh `≠ VACANT` đổi hình thái hoặc khác ý định `DECLARED`.
6. **`MATERIAL_SPOOF_SUSPECTED`** — Tầng 2 phủ quyết vật giả (không bao giờ đè lên bước 1–3). Nếu vượt qua cả 6 bước → **`PASS`** (`ledger_committed = True`, `carousel_rotation_allowed = True`).

Xem ma trận chuyển trạng thái đầy đủ 11 trạng thái của `W1`, tiêu chí cổng `W2/W3`, cùng các quy trình quản trị **W4 (Nhập hàng, Xuất hủy, Kiểm kê)** và **W5 (Thêm người, Đổi quyền, Nghỉ việc)** tại [`src/tang_2_logic_va_thi_giac/quy_trinh/README.md`](../../src/tang_2_logic_va_thi_giac/quy_trinh/README.md), [`dac_ta_w4_nhap_hang_va_kiem_ke.md`](../../src/tang_2_logic_va_thi_giac/quy_trinh/dac_ta_w4_nhap_hang_va_kiem_ke.md) và [`dac_ta_w5_quan_ly_nguoi_dung.md`](../../src/tang_2_logic_va_thi_giac/quy_trinh/dac_ta_w5_quan_ly_nguoi_dung.md).

---

## 5. Ma trận Xử lý Mọi Lỗi Bên trong Quy trình

| Tình huống lỗi | Mã lỗi | Ai/Cơ chế xử lý | Có khóa xoay PLC? | Có cho tự sửa? | Lưu ảnh bằng chứng |
| :--- | :---: | :--- | :---: | :---: | :---: |
| **Vật đặt kênh/tràn viền (`MECHANICAL_HAZARD`)** | `E104` | Vẽ vòng đỏ đúng hốc lỗi trên Kiosk | **CÓ (`0`)** | Có (tối đa `2` lượt) | `INCIDENT_180D` nếu hết lượt |
| **Dị vật lạ trên khay (`FOD_DETECTED`)** | `E104` | Yêu cầu lấy dị vật ra khỏi khay | **CÓ (`0`)** | Có (tối đa `2` lượt) | `INCIDENT_180D` nếu hết lượt |
| **Tia quang trục Z bị chắn (`THRU_BEAM_Z_BLOCKED`)** | `E206` | PLC chặn xoay cứng + Kiosk báo hạ vật cao | **CÓ (`0` cứng)** | Có (khi mở cửa sửa) | `INCIDENT_180D` nếu kéo dài |
| **Nghi vật giả (`MATERIAL_SPOOF_SUSPECTED`)** | `E103` | Tạo phiếu sai lệch ngay → đẩy lên Supervisor | Tùy cấu hình khóa khay | **KHÔNG** (tránh xóa dấu vết) | **Khóa cứng `INCIDENT_180D`** |
| **Đổi tráo hốc không khai báo (`UNDECLARED_SWAP`)** | `E103` | Tạo phiếu sai lệch gắn tên người đang mở | Tùy cấu hình khóa khay | **KHÔNG** | **Khóa cứng `INCIDENT_180D`** |
| **Lệch ngay trước khi mở (`PRE_OPEN_DISCREPANCY`)** | `E103` | Cảnh báo tách trách nhiệm khỏi người hiện tại | **CÓ (`0`)** | **KHÔNG** | **Khóa cứng `INCIDENT_180D`** |
| **Ảnh mờ / mất AprilTag (`REVIEW_REQUIRED`)** | `E105` | Chờ `300 ms`, xả buffer, chụp lại **đúng 1 lần** (`Retry-Once`); vẫn lỗi → khóa chờ Supervisor | **CÓ (`0`)** | Không (tránh vòng lặp) | `INCIDENT_180D` |
| **Mở cửa quá `120s` (`DOOR_TIMEOUT`)** | `E402` | Bật đèn vàng + còi nhắc nhở; giữ khóa phiên | **CÓ** (cửa chưa đóng) | Chờ người đóng cửa | `INCIDENT_180D` nếu vượt ngưỡng cảnh báo |
| **Sập nguồn khi cửa đã mở (`POWER_LOSS_MID_SESSION`)** | `E409` | `BOOT_RECOVERY` khóa khay ngay khi bật lại | **CÓ (`0`)** | **KHÔNG** (Supervisor kiểm kê) | Giữ nguyên ảnh `BEFORE` |
| **Đứt kết nối PLC / Mất Watchdog** | `E205` | Chuyển `/health/ready=503`, đóng băng phiên, tự nối lại giãn dần | **CÓ** (PLC tự cắt `205`) | Chờ khôi phục link | Ghi sự kiện `audit_logs` |
| **Supervisor tự duyệt lỗi của chính mình** | `E304` | Backend từ chối `403 FORBIDDEN` (`No Self-Approval`) | Giữ nguyên khóa | Yêu cầu Supervisor khác | Ghi nỗ lực vi phạm vào `audit_logs` |
