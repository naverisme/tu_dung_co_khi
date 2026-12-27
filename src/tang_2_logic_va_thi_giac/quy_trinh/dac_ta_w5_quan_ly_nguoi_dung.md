# Đặc tả con: `W5` Quản lý Vòng đời Người dùng & Quyền hạn (`quy_trinh/`)

> Thiết kế mức cài đặt cho các quy trình thêm người, đổi quyền, cấp lại thẻ/PIN, tạm khóa và cho nghỉ việc (`ONBOARD → ACTIVE → SUSPENDED → OFFBOARDED`), bổ sung cho [`quy_trinh/README.md`](README.md) và [`dac_ta_xac_thuc_rbac_va_audit_chain.md`](../../tang_3_du_lieu_bao_mat/bao_mat/dac_ta_xac_thuc_rbac_va_audit_chain.md).

---

## 1. Bất biến Bảo mật & Dữ liệu

1. **`Zero Hard-Delete Rule`:** **Cấm tuyệt đối `DELETE FROM users`** vì `transactions.user_id`, `pockets.holder_user_id`, `discrepancies.culprit_user_id` đều tham chiếu khóa ngoại tới `users`. Khi nhân viên nghỉ việc chỉ đặt `is_active = 0`, xóa/hủy hiệu lực `rfid_uid = NULL` (hoặc tiền tố lưu vết nếu cần tránh tái sử dụng), xóa `pin_hash = NULL`, `password_hash = NULL`, `totp_secret_enc = NULL`, và thu hồi toàn bộ `auth_sessions`.
2. **`LAST_ADMIN_GUARD`:** Hệ thống từ chối mọi thao tác hạ quyền (`role != 'ADMIN'`) hoặc khóa/nghỉ việc (`is_active = 0`) nếu sau giao dịch số lượng `ADMIN` đang hoạt động (`role = 'ADMIN' AND is_active = 1`) nhỏ hơn `1`.
3. **`No Unreturned Tools Offboard`:** Trước khi chuyển `OFFBOARD_USER`, hệ thống truy vấn `SELECT COUNT(*) FROM pockets WHERE holder_user_id = ?`. Nếu `> 0` → **chặn mặc định**, yêu cầu thu hồi dụng cụ (hoặc Admin `ESCALATED_OFFBOARD` có `note` + `TOTP + Re-Auth` để chuyển các món chưa trả thành phiếu `discrepancies`).
4. **Không ô nhiễm sổ cái dụng cụ:** `W5` chỉ ghi vào `users`, `auth_sessions`, `audit_logs` (và `discrepancies` khi ép nghỉ việc còn nợ đồ) — **không** chèn bản ghi giả vào `transactions`.

---

## 2. Ma trận Quyền hạn `W5` (`RBAC`)

| Thao tác | `OPERATOR` | `SUPERVISOR` | `ADMIN` | Yêu cầu bổ sung |
| :--- | :---: | :---: | :---: | :--- |
| `ONBOARD_USER` (thêm `OPERATOR`) | Không | Có (tùy chọn) | Có | `Re-Auth (60s)` |
| `ONBOARD_USER` (thêm `SUPERVISOR` / `ADMIN`) | Không | Không | **Chỉ `ADMIN`** | `Re-Auth (60s)` + `TOTP` |
| `UPDATE_TOOL_GROUPS` (đổi nhóm đồ được mượn) | Không | Có (với `OPERATOR`) | Có | `Re-Auth (60s)` |
| `REISSUE_RFID_OR_RESET_PIN` | Không | Có (với `OPERATOR`) | Có | `Re-Auth (60s)` + thu hồi mọi session cũ |
| `SUSPEND_USER` / `UNLOCK_USER` | Không | Có (với `OPERATOR`) | Có | `Re-Auth (60s)` + `reason` |
| `OFFBOARD_USER` (cho nghỉ việc) | Không | Không | **Chỉ `ADMIN`** | `Re-Auth (60s)` + `TOTP` + kiểm tra nợ đồ |
| `CHANGE_ROLE` (thăng/hạ vai trò) | Không | Không | **Chỉ `ADMIN`** | `Re-Auth (60s)` + `TOTP` + `LAST_ADMIN_GUARD` |

---

## 3. Sơ đồ Vòng đời Tài khoản Người dùng

```mermaid
stateDiagram-v2
    [*] --> ACTIVE : "ONBOARD_USER (ma NV duy nhat + the RFID + PIN/Pass)"
    ACTIVE --> ACTIVE : "UPDATE_TOOL_GROUPS / REISSUE_RFID / RESET_PIN"
    ACTIVE --> TEMP_LOCKED : "Sai PIN/Pass 5 lan (locked_until_utc = +5p)"
    TEMP_LOCKED --> ACTIVE : "Het 5p hoac Supervisor/Admin UNLOCK"
    ACTIVE --> SUSPENDED : "SUSPEND_USER (is_active=0, revoke sessions)"
    TEMP_LOCKED --> SUSPENDED : "SUSPEND_USER"
    SUSPENDED --> ACTIVE : "REACTIVATE_USER (Re-Auth + kiem tra RFID)"
    ACTIVE --> OFFBOARDED : "OFFBOARD_USER (0 no do hoac ESCALATED + TOTP)"
    SUSPENDED --> OFFBOARDED : "OFFBOARD_USER"
    OFFBOARDED --> [*] : "Giu ban ghi lich su, cam xoa cung"
```

---

## 4. Hợp đồng & Giả mã Các Nghiệp vụ Chính

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class UserMutationRequest:
    action: str                      # ONBOARD_USER | UPDATE_TOOL_GROUPS | REISSUE_RFID | RESET_PIN | SUSPEND_USER | OFFBOARD_USER | CHANGE_ROLE
    actor_user_id: str
    actor_role: str
    target_user_id: str | None
    employee_code: str | None
    full_name: str | None
    target_role: str | None          # OPERATOR | SUPERVISOR | ADMIN
    rfid_uid: str | None
    allowed_tool_groups: tuple[str, ...] | None
    reason_note: str
    reauth_token_id: str
    escalated_offboard: bool = False
```

```text
ham onboard_user(req):
  kiem_tra_rbac_va_reauth(req, require_totp=(req.target_role != "OPERATOR"))
  kiem_tra employee_code khong trung va rfid_uid khong trung trong users
  pin_hash = argon2id_hash(pin_tam_thoi_ngau_nhien)   # khong bao gio luu plaintext
  BEGIN IMMEDIATE:
    INSERT users(user_id=uuid, employee_code, full_name, role=req.target_role,
                 rfid_uid=norm(req.rfid_uid), pin_hash=pin_hash,
                 allowed_tool_groups_json=json(req.allowed_tool_groups), is_active=1)
    INSERT audit_logs(action="ONBOARD_USER", target_type="USER", target_id=user_id,
                      before_json=None, after_json=redact_secrets(user_row))
  COMMIT

ham offboard_user(req):
  kiem_tra_rbac_va_reauth(req, only_admin=True, require_totp=True)
  BEGIN IMMEDIATE:
    target = SELECT * FROM users WHERE user_id = req.target_user_id
    neu target.role == "ADMIN":
      active_admins = SELECT COUNT(*) FROM users WHERE role='ADMIN' AND is_active=1 AND user_id != req.target_user_id
      neu active_admins < 1: ROLLBACK; tra loi LAST_ADMIN_GUARD (E304)
    held = SELECT tray_id, pocket_id, tool_code FROM pockets WHERE holder_user_id = target.user_id
    neu len(held) > 0 va not req.escalated_offboard:
      ROLLBACK; tra loi USER_STILL_HOLDING_TOOLS
    neu len(held) > 0 va req.escalated_offboard:
      moi h -> INSERT discrepancies(discrepancy_type="OFFBOARD_WITH_UNRETURNED_TOOL",
                                    tray_id=h.tray_id, pocket_id=h.pocket_id,
                                    culprit_user_id=target.user_id, severity="ALERT_ONLY", status="OPEN")
    UPDATE auth_sessions SET revoked_at_utc = now WHERE user_id = target.user_id AND revoked_at_utc IS NULL
    UPDATE users SET is_active = 0, rfid_uid = NULL, pin_hash = NULL,
                     password_hash = NULL, totp_secret_enc = NULL, updated_at_utc = now
           WHERE user_id = target.user_id
    # Neu co bat module khuon mat tuy chon -> goi xoa vector sinh trac hoc (noi thi_giac_khuon_mat)
    INSERT audit_logs(action="OFFBOARD_USER", target_type="USER", target_id=target.user_id,
                      before_json=redact_secrets(target), after_json={"is_active": 0, "held_count": len(held)})
  COMMIT
```

- **Quy tắc chống tái gán thẻ nhầm:** khi cấp lại thẻ (`REISSUE_RFID_OR_RESET_PIN`), thẻ cũ bị xóa `rfid_uid = NULL` **trước** khi gán thẻ mới trong cùng 1 transaction `BEGIN IMMEDIATE`, đồng thời thu hồi mọi `auth_sessions` đang mở của người đó.
- **Bảo mật log:** `redact_secrets()` bắt buộc loại bỏ `pin_hash`, `password_hash`, `totp_secret_enc`, PIN thô và UID nhạy cảm (nếu cấu hình che) trước khi ghi vào `audit_logs.before_json` / `after_json`.
- **Liên kết sang Thị giác khuôn mặt:** xem thủ tục xóa embedding khuôn mặt khi `OFFBOARD_USER` tại [`../thi_giac_khuon_mat/dac_ta_dang_ky_va_xac_thuc_khuon_mat.md`](../thi_giac_khuon_mat/dac_ta_dang_ky_va_xac_thuc_khuon_mat.md).

---

## 5. Bảng Xử lý Lỗi

| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E301` | Mã nhân viên (`employee_code`) hoặc `rfid_uid` đã thuộc user khác | Trả `409 Conflict`, giữ nguyên dữ liệu cũ |
| `E302` | Thiếu `reauth_token` hoặc `TOTP` cho thao tác nhạy cảm (`ADMIN`, `CHANGE_ROLE`, `OFFBOARD`) | Chặn thực thi, mở hộp thoại xác thực lại |
| `E304` | Cố tự khóa / hạ quyền `ADMIN` duy nhất cuối cùng (`LAST_ADMIN_GUARD`) | Chặn `403`, bắt buộc tạo/chỉ định `ADMIN` thứ 2 trước |
| `409` (`USER_HOLDING_TOOLS`) | Cho nghỉ việc khi `pockets.holder_user_id` vẫn còn dụng cụ | Liệt kê danh sách món đang giữ; cấm tắt tài khoản thường |
| `400` (`ZERO_HARD_DELETE`) | Bất kỳ lệnh API/service nào yêu cầu xóa bản ghi `users` | Từ chối cứng, hướng dẫn chuyển sang `OFFBOARD_USER` |

---

## 6. Ma trận Kiểm thử Nghiệm thu (`TC-W5-*`)

| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-W5-01` | `ADMIN` thêm `OPERATOR` mới với `employee_code` và `rfid_uid` hợp lệ | Lưu `users` với `pin_hash` Argon2id (không plaintext), ghi `audit_logs` đã che secret |
| `TC-W5-02` | Thêm user mới trùng `rfid_uid` đang gán cho người khác | Bị `UNIQUE(rfid_uid)` chặn, trả `409` |
| `TC-W5-03` | `SUPERVISOR` thử tạo `ADMIN` hoặc gọi `CHANGE_ROLE` | Bị chặn `403`, ghi `audit_logs` nỗ lực trái quyền |
| `TC-W5-04` | `ADMIN` đổi thẻ RFID (`REISSUE_RFID`) cho `OPERATOR` đang đăng nhập | Thẻ cũ hết hiệu lực ngay, mọi `auth_sessions` cũ bị đặt `revoked_at_utc` |
| `TC-W5-05` | `SUSPEND_USER` trong khi user không giữ `lock_id=1` | `is_active=0`, không quẹt thẻ mở tủ được nữa, vẫn giữ nguyên lịch sử |
| `TC-W5-06` | `OFFBOARD_USER` khi nhân viên còn giữ `2` mũi khoan | Bị chặn mặc định; chỉ cho phép khi `escalated_offboard=True` + `TOTP`, đồng thời sinh `2` phiếu `discrepancies` |
| `TC-W5-07` | Hạ quyền hoặc `OFFBOARD` tài khoản `ADMIN` duy nhất còn lại | Bị `LAST_ADMIN_GUARD` chặn cứng |
| `TC-W5-08` | Cố gọi `DELETE FROM users` khi user đã có giao dịch | FK chặn lỗi toàn vẹn (`Zero Hard-Delete`), lịch sử `transactions` nguyên vẹn |
