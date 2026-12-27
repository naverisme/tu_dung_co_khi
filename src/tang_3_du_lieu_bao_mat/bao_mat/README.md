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

## 3. Logic Cốt lõi & Tham số Tối ưu cho Raspberry Pi 4
1. **Tham số `Argon2id` chuẩn Pi 4 (ARM64):** `memory_cost = 16384 KiB` (16 MB), `time_cost = 2`, `parallelism = 2` → độ trễ `~90–140 ms`/lần xác thực (an toàn bộ nhớ và không treo CPU như mặc định 64 MB trên máy bàn). Tuyệt đối không lưu plaintext hay MD5/SHA1.
2. **Chống đoán mật khẩu:** sai `5` lần liên tiếp → khóa tạm `5 phút` (`locked_until_utc`).
3. **Re-Auth dùng 1 lần (`60s`):** bắt buộc cho `resolve discrepancy`, `emergency unlock`, `publish/rollback profile`, `restore DB`, `change role`. Token bị hủy ngay sau 1 lần dùng.
4. **Luật `No Self-Approval`:** nếu `current_user == culprit_user_id` → từ chối `E304 (403 FORBIDDEN)`.
5. **Thuật toán kiểm toán chuỗi băm (`verify_chain()`):** khởi tạo `prev = "GENESIS"`, lặp theo `seq ASC`: tính lại `SHA256(f"{prev}|{event_at_utc}|{actor_user_id or ''}|{action}|{target_id}|{after_json or ''}")`; chỉ cần lệch 1 ký tự ở bất kỳ dòng nào (`prev_hash != prev` hoặc `hash != row_hash`) → báo `E502` ngay lập tức.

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
- Đặc tả con mức phát triển: [`dac_ta_xac_thuc_rbac_va_audit_chain.md`](dac_ta_xac_thuc_rbac_va_audit_chain.md) (`TC-SEC-01..08`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`xac_thuc_va_phien/`](xac_thuc_va_phien/README.md) — Xác thực đa yếu tố, khóa tạm khi sai nhiều lần và vòng đời phiên.
- [`phan_quyen_rbac/`](phan_quyen_rbac/README.md) — Cưỡng chế vai trò, `Local-Only`, `Re-Auth` và cấm tự duyệt lỗi chính mình.
- [`nhat_ky_kiem_toan/`](nhat_ky_kiem_toan/README.md) — Ghi nhật ký chuỗi băm chống sửa lén và kiểm tra toàn vẹn chuỗi.
