# Đặc tả Giao diện Kỹ sư Setup & Bảo trì (`src/tang_4_giao_dien/ky_su_setup_va_bao_tri/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Màn hình kỹ thuật cho `ADMIN / ENGINEER` cài đặt khay mới an toàn, chẩn đoán trực tiếp I/O PLC/Camera, quản trị user và bảo trì hệ thống 24/7 trên Pi 4.
- **Ranh giới:** Chỉ cho phép từ Admin VLAN / IP allowlist (HTTPS) hoặc tại tủ. **Cấm** xóa/sửa trực tiếp `transactions` và `audit_logs`.

## 2. Đặc tính & Danh mục Màn hình (`SCR-ENG-01..04`)
| Mã màn hình | Tên | Chức năng chính | Ràng buộc Bảo mật |
| :---: | :--- | :--- | :--- |
| `SCR-ENG-01` | Setup Wizard khay | `MAINTENANCE_MODE → DRAFT → DRY-RUN → PUBLISH vN / ROLLBACK` | Nút `PUBLISH` khóa cứng tới khi `DRY-RUN PASS` + `Re-Auth` |
| `SCR-ENG-02` | Chẩn đoán Live I/O | Xem `DI0..DI7`, `IR0..IR5`, test LED, live camera + 4 AprilTag | Chỉ xem/test khi khay đang `MAINTENANCE` |
| `SCR-ENG-03` | Quản trị User & RBAC | Tạo user, gán RFID, reset PIN/Pass, đổi vai trò | Cấm tự hạ quyền `ADMIN` duy nhất cuối cùng + `Re-Auth` |
| `SCR-ENG-04` | Sức khỏe Pi 4 & Ops | CPU, `SoC °C`, RAM, đĩa trống, Backup/Restore, xuất `.zip` | Che secret khi xuất hộp đen; `TOTP + Re-Auth` khi Restore |

**Tiêu chí nghiệm thu (DoD):** publish bản mới không làm gián đoạn khay khác; `ROLLBACK` về `v(N-1)` thành công dưới `2s` và ghi diff vào `audit_logs`.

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
- Đặc tả con mức phát triển: [`dac_ta_luong_setup_va_chan_doan.md`](dac_ta_luong_setup_va_chan_doan.md) (`TC-UI-ENG-01..06`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`wizard_cai_dat_khay/`](wizard_cai_dat_khay/README.md) — Luồng từng bước cài đặt khay, chạy thử và phát hành/quay lui phiên bản.
- [`chan_doan_phan_cung/`](chan_doan_phan_cung/README.md) — Màn hình xem trực tiếp I/O PLC, camera, đèn LED và cảm biến.
- [`quan_tri_user_va_he_thong/`](quan_tri_user_va_he_thong/README.md) — Giao diện quản trị người dùng, sức khỏe Pi 4, sao lưu và xuất hộp đen.
