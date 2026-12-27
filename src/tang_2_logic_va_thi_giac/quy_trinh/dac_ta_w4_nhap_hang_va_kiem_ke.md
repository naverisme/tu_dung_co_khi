# Đặc tả con: `W4` Nhập hàng, Xuất hủy & Kiểm kê Chu kỳ (`quy_trinh/`)

> Thiết kế mức cài đặt cho các quy trình quản trị vật tư hàng ngày (`RESTOCK`, `SCRAP_REMOVE`, `CYCLE_COUNT`), bổ sung cho [`quy_trinh/README.md`](README.md) và [`dac_ta_w1_session_fsm.md`](dac_ta_w1_session_fsm.md).

---

## 1. Nguyên tắc An toàn & Phân quyền (`RBAC`)

| Nghiệp vụ (`intent`) | Vai trò được phép | Kênh bắt buộc | `Re-Auth (60s)` | Có khóa `active_sessions (lock_id=1)`? |
| :--- | :---: | :---: | :---: | :---: |
| `RESTOCK_BULK_BIN` (nạp vật tư tiêu hao) | `SUPERVISOR`, `ADMIN` | `KIOSK_LOCAL` (`127.0.0.1`) | **Có** | **Có** |
| `RESTOCK_SLOT_TOOL` (bù/thêm dụng cụ hốc) | `SUPERVISOR`, `ADMIN` | `KIOSK_LOCAL` (`127.0.0.1`) | **Có** | **Có** |
| `SCRAP_REMOVE` (xuất hủy hỏng/mòn) | `SUPERVISOR`, `ADMIN` | `KIOSK_LOCAL` (`127.0.0.1`) | **Có** | **Có** |
| `CYCLE_COUNT` (kiểm kê định kỳ/đột xuất) | `SUPERVISOR`, `ADMIN` | `KIOSK_LOCAL` (`127.0.0.1`) | **Có** | **Có** |

- **Luật bất biến:**
  1. Mọi thao tác mở cửa tủ trong `W4` **dùng chung `active_sessions (lock_id = 1)`** với `W1` — cấm tuyệt đối vừa nhập hàng vừa có công nhân mượn đồ.
  2. Mọi thay đổi số lượng tồn kho **không bao giờ sửa tay `pockets` mà bỏ qua camera/cân**; luôn chụp cặp `BEFORE` + `AFTER` (và đọc `LoadCell` ổn định với `BULK_BIN`).
  3. **Kiểm kê không được xóa trách nhiệm:** nếu `CYCLE_COUNT` phát hiện thiếu đồ so với sổ cái, hệ thống **bắt buộc mở phiếu `discrepancies`** (`severity='ALERT_ONLY'` hoặc `'BLOCK_ROTATION'`) thay vì âm thầm ghi đè `current_qty`.
  4. Lưu dữ liệu tham chiếu phiếu nhập (`po_ref`, `lot_no`, `reason_code`, `qty_delta`, `weight_delta_g`, `declared_scrap_sku`) trong `transactions.metrics_json` (giữ nguyên lược đồ bất biến Append-Only).

---

## 2. Hợp đồng Dữ liệu (`Dataclass`)

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class InventoryOpRequest:
    op_session_id: str
    intent: str                  # "RESTOCK" | "SCRAP_REMOVE" | "CYCLE_COUNT"
    sub_mode: str                # "RESTOCK_BULK_BIN" | "RESTOCK_SLOT_TOOL" | "SCRAP_REMOVE" | "CYCLE_COUNT"
    tray_id: str
    actor_user_id: str
    reauth_token_id: str
    target_pocket_ids: tuple[str, ...]
    declared_qty_deltas: dict[str, int]   # +N khi nap, -N khi xuat huy, {} khi kiem ke
    document_ref: str                     # Ma PO / phieu xuat huy / dot kiem ke (bat buoc khong rong)
    reason_note: str                      # Ly do bat buoc >= 5 ky tu voi SCRAP_REMOVE / CYCLE_COUNT
```

---

## 3. Luồng Xử lý 4 Nghiệp vụ

```mermaid
flowchart TD
    AUTH["1. Re-Auth (60s) + Kiem tra 127.0.0.1 + Lock_id=1"] --> CHK{"trays.status == 'ACTIVE'?"}
    CHK -->|"Khong"| DENY["Tu choi (E401 / LOCKED_DISCREPANCY)"]
    CHK -->|"Co"| MOVE["2. MOVE_TRAY -> Chup BEFORE (+ can W_before neu BULK_BIN)"]
    MOVE --> OPEN["3. Nha chot cua (120s) - Quan doc nap / xuat huy / dem"]
    OPEN --> CLOSE["4. Dong cua + Z-Beam thong -> Chup AFTER (+ can W_after)"]
    CLOSE --> MODE{"sub_mode?"}
    MODE -->|"RESTOCK_BULK_BIN"| BULK["Tinh delta = round((W_after - W_before) / unit_weight_g)"]
    MODE -->|"RESTOCK_SLOT_TOOL"| SLOT["T1 hinh hoc + T2 AI vat lieu tren hoc vua nap"]
    MODE -->|"SCRAP_REMOVE"| SCRAP["Xac nhan chi hoc khai bao mat di, 0 FOD/HAZARD"]
    MODE -->|"CYCLE_COUNT"| COUNT["So sanh ledger vs AFTER (khong tu sua an)"]
    BULK --> VER{"Khop khai bao & 0 HAZARD/FOD?"}
    SLOT --> VER
    SCRAP --> VER
    COUNT --> VAR{"Phat hien lech?"}
    VER -->|"Co"| COMMIT["5. BEGIN IMMEDIATE: transactions + pockets + audit_logs + giai phong lock"]
    VER -->|"Khong"| HOLD["Tao discrepancies (INCIDENT_180D) + khoa xoay PLC"]
    VAR -->|"Khong"| COMMIT
    VAR -->|"Co"| DISC["Giu nguyen so cai cu, tao CYCLE_COUNT_VARIANCE (W3 xu ly)"]
```

---

## 4. Chi tiết Quy tắc & Giả mã Nguyên tử

### A. Nhập vật tư tiêu hao (`RESTOCK_BULK_BIN`)
- Yêu cầu: `pockets.unit_weight_g > 0`, `std_r <= 0.045` (tín hiệu cân tĩnh sau lọc nhiễu), `declared_qty_deltas[pid] > 0`.
- Công thức đối soát:
  - `expected_delta_g = declared_qty * unit_weight_g`
  - `observed_delta_g = weight_after_g - weight_before_g`
  - Cho phép dung sai tối đa: `abs(observed_delta_g - expected_delta_g) <= max(0.5 * unit_weight_g, 2.0)` (tương đương sai lệch `< 0.5` đơn vị chi tiết).
- Phủ quyết nếu: camera phát hiện vật tràn khỏi khay (`MECHANICAL_HAZARD`), dị vật lạ (`FOD_DETECTED`), hoặc `observed_delta_g <= 0` khi khai báo nạp dương.

### B. Nhập/bù dụng cụ vào hốc (`RESTOCK_SLOT_TOOL`)
- Chỉ cho phép tác động trên hốc khai báo (`target_pocket_ids`).
- Các hốc không khai báo (`static pockets`) phải không thay đổi so với `BEFORE` (chống nhân lúc nạp hàng tráo đồ ở hốc bên cạnh).
- **Bắt buộc chạy Tầng 2 (`MaterialVerifierV2`)** trên mọi hốc vừa chuyển `VACANT → OCCUPIED` để chặn việc nạp sai mã dụng cụ hoặc nhầm phôi giả.
- Nếu hốc đang có `holder_user_id != NULL` (sổ cái báo công nhân đang giữ), hệ thống cảnh báo `POCKET_STILL_HELD`: không tự xóa nợ công nhân nếu thiếu xác nhận chuyển `RESTOCK_REPLACE_LOST` kèm `document_ref`.

### C. Xuất hủy (`SCRAP_REMOVE`)
- `declared_qty_deltas[pid] < 0`, `document_ref` (số biên bản hủy) và `reason_note` không được rỗng.
- Với `SLOT_TRAY`: chuyển `OCCUPIED → VACANT`, `current_qty = 0`, `holder_user_id = NULL`, `status = 'SCRAP_PASS'`.
- Với `BULK_BIN`: giảm `current_qty` theo `round(abs(observed_delta_g) / unit_weight_g)` khi khớp khai báo trong dung sai.

### D. Kiểm kê Chu kỳ (`CYCLE_COUNT`)
- Mở cửa, xác thực `BEFORE` & `AFTER` để chắc chắn không ai rút/thêm trộm trong lúc kiểm kê; sau đó so `pockets.current_state` / `current_qty` với trạng thái quan sát được.
- Khớp 100%: ghi `transactions(status='CYCLE_COUNT_PASS')`, cập nhật thời điểm kiểm kê trong `metrics_json`.
- Có lệch: ghi `transactions(status='CYCLE_COUNT_VARIANCE', plc_rotation_allowed=0)`, sinh phiếu `discrepancies(discrepancy_type='CYCLE_COUNT_VARIANCE', severity='BLOCK_ROTATION')` và khóa khay chuyển sang `W3` để Quản đốc thứ hai hoặc Admin kiểm tra đối chứng (không tự sửa sổ cái một chiều).

### E. Giả mã Ghi Nguyên tử (`BEGIN IMMEDIATE`)

```text
ham commit_w4_atomic(req, before_ev, after_ev, decision, extra_metrics):
  BEGIN IMMEDIATE:
    neu req.intent == "CYCLE_COUNT" va decision.has_variance:
      INSERT transactions(status="CYCLE_COUNT_VARIANCE", plc_rotation_allowed=0, metrics_json=...)
      INSERT discrepancies(discrepancy_type="CYCLE_COUNT_VARIANCE", severity="BLOCK_ROTATION", status="OPEN")
      UPDATE trays SET status='LOCKED_DISCREPANCY', updated_at_utc=now WHERE tray_id=req.tray_id
      UPDATE evidence_files SET retention_class='INCIDENT_180D' WHERE evidence_id IN (before_ev, after_ev)
    nguoc lai:
      INSERT transactions(status=map_status(req.intent), plc_rotation_allowed=1, metrics_json=...)
      UPDATE pockets SET current_state=..., current_qty=..., holder_user_id=..., last_tx_id=tx_id
      # (Voi RESTOCK_SLOT_TOOL: chi xoa holder_user_id khi co co replace_lost + document_ref)
    INSERT audit_logs(action=req.sub_mode, target_type="TRAY", target_id=req.tray_id,
                      before_json=..., after_json=..., prev_hash=..., row_hash=...)
    DELETE FROM active_sessions WHERE lock_id = 1
  COMMIT
  plc.publish_decision(readback_verified=True)
```

---

## 5. Bảng Xử lý Lỗi

| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E302` | Thiếu `reauth_token` hoặc hết hạn `60s` | Từ chối mở phiên `W4`, yêu cầu xác thực lại |
| `E303` | Gọi `RESTOCK`/`SCRAP_REMOVE` từ LAN thay vì `127.0.0.1` | Chặn tuyệt đối (`LOCAL_ONLY_VIOLATION`) |
| `E401` | Đang có phiên `W1` hoặc `W4` khác giữ `lock_id = 1` | Từ chối (`CABINET_BUSY`) |
| `E103` | Sai lệch cân/số lượng nạp, nạp sai vật liệu (`SPOOF`), đổi tráo hốc tĩnh | Không commit tồn kho, giữ `INCIDENT_180D`, sinh phiếu `W3` |
| `E104` | Vật tràn viền hoặc dị vật sau khi đóng cửa | Khóa xoay PLC (`0`), cho phép tự sửa `≤ 2` lượt |
| `E105` | Cân `LoadCell` lơ lửng (`std_r > 0.045`) hoặc mất AprilTag sau `Retry-Once` | Dừng commit, khóa khay chờ kiểm tra thủ công |

---

## 6. Ma trận Kiểm thử Nghiệm thu (`TC-W4-*`)

| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-W4-01` | `RESTOCK_BULK_BIN` nạp đúng `+50` con ốc (`10g/con`, `ΔW = +501g`) | Commit `RESTOCK_PASS`, `current_qty += 50`, `metrics_json` có `po_ref`, giải phóng `lock_id=1` |
| `TC-W4-02` | `RESTOCK_BULK_BIN` khai báo `+50` nhưng chỉ bỏ `+40` (`ΔW = +400g`) | Từ chối commit, ghi `discrepancies`, `retention_class='INCIDENT_180D'`, `COIL3=0` |
| `TC-W4-03` | `RESTOCK_SLOT_TOOL` bỏ sai mã dụng cụ / phôi giả vào hốc trống | Tầng 2 phủ quyết `MATERIAL_SPOOF_SUSPECTED`, không tăng tồn kho |
| `TC-W4-04` | `RESTOCK_SLOT_TOOL` lén rút đồ ở hốc tĩnh không khai báo | Bắt `UNDECLARED_SWAP_DETECTED`, khóa khay đẩy `W3` |
| `TC-W4-05` | `SCRAP_REMOVE` thiếu `document_ref` hoặc `reason_note` | Chặn ngay ở bước kiểm tra đầu vào, không mở chốt cửa |
| `TC-W4-06` | `CYCLE_COUNT` phát hiện thiếu `1` cờ lê so với sổ cái | Không tự xóa số lượng; ghi `CYCLE_COUNT_VARIANCE`, khóa khay `LOCKED_DISCREPANCY` |
| `TC-W4-07` | Công nhân (`OPERATOR`) hoặc gọi từ LAN kích hoạt `RESTOCK` | Chặn `403` / `E303`, ghi vết vào `audit_logs` |
| `TC-W4-08` | Mở `RESTOCK` khi `W1 BORROW` đang giữ `lock_id = 1` | SQLite/FSM chặn ngay `E401` |
