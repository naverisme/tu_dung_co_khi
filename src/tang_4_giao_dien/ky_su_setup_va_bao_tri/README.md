# Đặc tả Giao diện Kỹ sư Setup & Bảo trì (`src/tang_4_giao_dien/ky_su_setup_va_bao_tri/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Màn hình kỹ thuật cho `ADMIN / ENGINEER` cài đặt khay mới an toàn, chẩn đoán trực tiếp I/O PLC/Camera, quản trị user và bảo trì hệ thống 24/7 trên Pi 4.
- **Ranh giới:** Chỉ cho phép từ Admin VLAN / IP allowlist (HTTPS) hoặc tại tủ. **Cấm** xóa/sửa trực tiếp `transactions` và `audit_logs`.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **4 phân khu:**
  1. `Setup Wizard` (`MAINTENANCE_MODE → DRAFT → DRY-RUN → VERIFIED → PUBLISH vN / ROLLBACK`).
  2. `Live Diagnostics`: trạng thái `DI0..DI7`, `IR0..IR5`, test LED, live camera + 4 AprilTag.
  3. `Quản trị User & RBAC`: tạo user, gán RFID, reset PIN/Password, khóa/mở tài khoản.
  4. `Sức khỏe Pi 4 & Ops`: CPU, nhiệt độ SoC, RAM, đĩa trống, nút Backup/Restore, xuất hộp đen `.zip`.

## 3. Logic Cốt lõi
1. **Không sửa trực tiếp cấu hình đang chạy:** bắt buộc đi qua `DRAFT → DRY-RUN PASS` mới mở khóa nút `PUBLISH`.
2. **Bảo vệ vận hành 24/7:** yêu cầu `Password + TOTP offline + Re-Auth` cho `Publish`, `Rollback`, `Đổi quyền user`, `Restore DB`; idle timeout `10 phút`.
3. **Chẩn đoán sự cố nhanh:** 1 nút xuất gói `.zip` (log, ảnh lỗi gần nhất, thông số PLC/Camera đã che mật khẩu).

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    M["1. MAINTENANCE_MODE"] --> D["2. Tao DRAFT (K,D + Hoc + Nen)"]
    D --> DR["3. Chay thu DRY-RUN"]
    DR -->|"FAIL"| D
    DR -->|"PASS"| PUB["4. Re-Auth + PUBLISH vN"]
    PUB -->|"Loi thuc dia"| RB["ROLLBACK ve v(N-1)"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E302` | Thiếu TOTP / Re-Auth | Chặn thao tác `PUBLISH`/`ROLLBACK`/`Restore` |
| `E401` | Bật bảo trì khi đang có người mượn đồ | Từ chối cho tới khi đóng phiên hiện tại |
| `E501` | Đĩa trống `< 10%` hoặc `SoC > 75°C` | Hiển thị cảnh báo đỏ trên bảng sức khỏe |

## 6. Cấu trúc File & Kiểm chứng
- `__init__.py` — khung thiết kế chờ triển khai ở Giai đoạn 4 ([LO_TRINH.md](../../../docs/LO_TRINH.md)).
