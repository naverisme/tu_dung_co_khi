# Đặc tả Bảo mật, Phân quyền & Kiểm toán (`src/tang_3_du_lieu_bao_mat/bao_mat/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Cưỡng chế xác thực đa mức (`AuthN`), phân quyền 4 vai trò (`RBAC`), chống gian lận nội bộ và duy trì nhật ký kiểm toán chuỗi băm chống sửa lén.
- **Ranh giới:** Không tin giao diện (ẩn nút không phải bảo mật). Mọi kiểm tra thực hiện tại biên Backend trước khi gọi vào Domain.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **3 vai trò người dùng + 1 tiến trình nền:**
  - `OPERATOR`: tại tủ (`127.0.0.1` / Native), `RFID + PIN`, idle `30–45s`.
  - `SUPERVISOR`: LAN HTTPS + tại tủ khi mở khẩn, `Argon2id` + `Re-Auth`, idle `15 phút`.
  - `ADMIN`: Admin VLAN / allowlist IP, `Argon2id + TOTP offline + Re-Auth`, idle `10 phút`.
  - `SYSTEM`: user Linux riêng (non-root), không có UI.
- **Chuỗi băm `audit_logs`:** `row_hash = SHA256(prev_hash || event_at_utc || actor_user_id || action || target_id || after_json)`.

## 3. Logic Cốt lõi
1. **Hash mật khẩu/PIN chuẩn mạnh:** dùng `Argon2id` (tuyệt đối không lưu plaintext hay MD5/SHA1).
2. **Chống đoán mật khẩu:** sai `5` lần liên tiếp → khóa tạm `5 phút` (`locked_until_utc`).
3. **Re-Auth dùng 1 lần (`60s`):** bắt buộc cho `resolve discrepancy`, `emergency unlock`, `publish/rollback profile`, `restore DB`, `change role`.
4. **Luật `No Self-Approval`:** nếu `current_user == culprit_user_id` → từ chối `E304 (403 FORBIDDEN)`.
5. **Kiểm toán chuỗi băm (`verify-chain`):** quét tuần tự `audit_logs` để chứng minh file `.db` chưa bị sửa lén offline.

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    REQ["Yeu cau thao tac"] --> NET{"Dung mang nguon?"}
    NET -->|"Sai (vd LAN goi mo cua)"| E303["Chan E303"]
    NET -->|"Dung"| AUTH{"Phien hop le?"}
    AUTH -->|"Khong"| E301["Chan E301"]
    AUTH -->|"Co"| RBAC{"Du quyen & Khong tu duyet?"}
    RBAC -->|"Khong"| E304["Chan E304"]
    RBAC -->|"Co"| LOG["Thuc thi + Ghi audit_logs chuoi bam"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E301` | Sai PIN/mật khẩu hoặc tài khoản bị khóa | Trả lỗi, tăng bộ đếm khóa tạm |
| `E302` | Thiếu `reauth_token` còn hạn | Yêu cầu xác thực lại trước khi ghi |
| `E303` | Vi phạm `Local-Only` cho lệnh cơ khí | Chặn tuyệt đối, ghi `audit_logs` |
| `E304` | Tự giải tỏa lỗi của chính mình | Chặn `403`, yêu cầu Supervisor khác |

## 6. Cấu trúc File & Kiểm chứng
- `__init__.py` — khung mở rộng cho Giai đoạn 2 ([LO_TRINH.md](../../../docs/LO_TRINH.md)).
- Tài liệu chi tiết: [csdl_va_phan_quyen.md](../../../docs/03_tang_3_du_lieu_bao_mat/csdl_va_phan_quyen.md).
