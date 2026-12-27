# Đặc tả con: Xác thực, Ma trận Quyền RBAC & Chuỗi Băm Audit (`bao_mat/`)

> Thiết kế bảo mật mức cài đặt cho [`src/tang_3_du_lieu_bao_mat/bao_mat/`](README.md) trên Raspberry Pi 4.

---

## 1. Tham số Mật mã & Vòng đời Token
- **`Argon2id` (tối ưu ARM64 Pi 4):** `memory_cost = 16384 KiB`, `time_cost = 2`, `parallelism = 2`, `hash_len = 32`, `salt_len = 16` → `~90–140 ms`/lần xác thực.
- **`TOTP` offline cho `ADMIN`:** chuẩn `RFC 6238` (`SHA1`, `6` chữ số, bước `30 s`, cửa sổ lệch `±1`); `totp_secret_enc` mã hóa AES-GCM bằng khóa đặt tại `/etc/cabinet/master.key` (`chmod 600`, không nằm trong repo Git).
- **Vòng đời Token (chỉ lưu `SHA-256(token)` trong bảng `auth_sessions`):**
  - `KIOSK_LOCAL`: idle `45 s`, hủy ngay sau `COMMIT_PASS` `3 s`.
  - `LAN_WEB (SUPERVISOR)`: idle `15 phút`, cookie `HttpOnly + Secure + SameSite=Strict`.
  - `LAN_WEB (ADMIN)`: idle `10 phút`, allowlist IP quản trị.
  - `REAUTH_TOKEN`: hiệu lực `60 s`, **dùng đúng 1 lần duy nhất** rồi thu hồi.
- **Chống brute-force:** `failed_attempts >= 5` → khóa `locked_until_utc = now + 5 phút` (`E301`).

## 2. Ma trận Quyền Chi tiết (`Action × Role × Network × Re-Auth`)
| Hành động | `OPERATOR` | `SUPERVISOR` | `ADMIN` | Mạng yêu cầu | `Re-Auth` |
| :--- | :---: | :---: | :---: | :--- | :---: |
| Mượn / trả dụng cụ tại tủ | Có (nhóm cấp) | Có | Có | **Chỉ `127.0.0.1`** | Không |
| Xem đồ người khác đang giữ | **Không** | Có | Có | Local / LAN HTTPS | Không |
| Giải tỏa sai lệch (`resolve`) | **Không** | Có *(≠ culprit)* | Xem | Local / LAN HTTPS | **Bắt buộc** |
| Mở khóa tủ khẩn cấp | **Không** | Có | Có | **Chỉ `127.0.0.1`** | **Bắt buộc** |
| Khóa tạm tài khoản `OPERATOR` | **Không** | Có | Có | Local / LAN HTTPS | **Bắt buộc** |
| Setup / `PUBLISH` / `ROLLBACK` khay | **Không** | **Không** | Có | Admin VLAN / Local | **Bắt buộc + TOTP** |
| Quản trị user & phân quyền | **Không** | **Không** | Có *(không tự hạ quyền cuối)* | Admin VLAN / Local | **Bắt buộc + TOTP** |
| Backup / Restore DB | **Không** | **Không** | Có | Admin VLAN / Local | **Bắt buộc + TOTP** |
| Xóa / sửa `transactions` & `audit_logs` | **CẤM** | **CẤM** | **CẤM** | — | — |

## 3. Thuật toán Chuỗi Băm Kiểm toán (`audit_logs`)
```python
import hashlib

def compute_audit_hash(
    prev_hash: str,
    event_at_utc: str,
    actor_user_id: str | None,
    action: str,
    target_id: str,
    after_json: str | None,
) -> str:
    payload = f"{prev_hash}|{event_at_utc}|{actor_user_id or ''}|{action}|{target_id}|{after_json or ''}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
```
- Dòng đầu tiên dùng `prev_hash = "GENESIS"`.
- Hàm `verify_chain(conn)` đọc `seq ASC`, xác minh `row.prev_hash == expected_prev` và `row.row_hash == compute_audit_hash(...)`. Lệch bất kỳ dòng nào → trả `E502` kèm `seq` bị lỗi.

## 4. Ma trận Kiểm thử Nghiệm thu (`TC-SEC-*`)
| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-SEC-01` | Nhập sai PIN `5` lần liên tiếp | Lần `6` nhập đúng vẫn bị chặn `E301` trong `5 phút` |
| `TC-SEC-02` | Gọi lệnh mở cửa Kiosk từ IP LAN `192.168.1.50` | Bị chặn `E303` dù token hợp lệ |
| `TC-SEC-03` | Dùng lại `REAUTH_TOKEN` lần thứ `2` | Từ chối `E302` |
| `TC-SEC-04` | `SUPERVISOR` tự giải tỏa phiếu `culprit == self` | Chặn `E304 (403)` và ghi vết `audit_logs` |
| `TC-SEC-05` | `ADMIN` duy nhất tự hạ quyền về `OPERATOR` | Từ chối bảo vệ khóa hệ thống |
| `TC-SEC-06` | Dùng mã `TOTP` lệch quá `±1` cửa sổ `30s` | Từ chối `E301` |
| `TC-SEC-07` | Sửa `1` ký tự `action` ở bản ghi giữa `audit_logs` (offline) | `verify_chain()` phát hiện đúng `seq` và trả `E502` |
| `TC-SEC-08` | Đo độ trễ `Argon2id` trên Pi 4 ARM64 | Nằm trong khoảng `~90–200 ms`, `RAM <= 24 MB` |
