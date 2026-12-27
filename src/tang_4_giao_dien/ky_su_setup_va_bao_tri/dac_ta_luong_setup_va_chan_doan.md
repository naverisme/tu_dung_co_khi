# Đặc tả con: Luồng Wizard Cài đặt, Chẩn đoán Live I/O & Bảo trì 24/7 (`ky_su_setup_va_bao_tri/`)

> Thiết kế luồng tác nghiệp chi tiết cho `ADMIN / ENGINEER` trên `SCR-ENG-01..04`, bổ sung cho [`README.md`](README.md), [`dac_ta_w2_setup_va_w3_ngoai_le.md`](../../tang_2_logic_va_thi_giac/quy_trinh/dac_ta_w2_setup_va_w3_ngoai_le.md), [`dac_ta_w5_quan_ly_nguoi_dung.md`](../../tang_2_logic_va_thi_giac/quy_trinh/dac_ta_w5_quan_ly_nguoi_dung.md) và [`dac_ta_migration_va_backup_247.md`](../../tang_3_du_lieu_bao_mat/co_so_du_lieu/dac_ta_migration_va_backup_247.md).

---

## 1. Luồng 4 Nhiệm vụ Chính của Kỹ sư / Quản trị viên

```mermaid
flowchart LR
    WIZ["SCR-ENG-01: Setup Wizard khay (W2)"] --> M["MAINTENANCE_MODE"] --> D["DRAFT (ChArUco, 4 tag, ROI, nen)"] --> DR["DRY-RUN (4 tieu chi)"] --> PUB["TOTP + Re-Auth -> PUBLISH vN"]
    PUB -->|"Loi thuc dia"| RB["ROLLBACK v(N-1)"]
    IO["SCR-ENG-02: Live I/O"] --> IO1["Doc DI/IR, test LED, check AprilTag (chi khi MAINTENANCE)"]
    USR["SCR-ENG-03: Quan tri User (W5)"] --> U1["Onboard / RFID / Reset PIN / Suspend / Offboard (TOTP)"]
    OPS["SCR-ENG-04: Suc khoe & Ops 24/7"] --> O1["CPU/SoC/RAM/Dia -> Backup / Restore (TOTP) / Xuat hop den .zip"]
```

---

## 2. Quy tắc An toàn Mức Giao diện & Vận hành

1. **Khóa nút `PUBLISH` (`SCR-ENG-01`):** chỉ mở khóa khi cả 4 tiêu chí `DRY-RUN` đều xanh (`reproj_err <= 2.0 px`, khay rỗng `0` báo lỗi giả, khay đủ `100%` đúng, test kênh/vật giả bắt đúng lỗi). Không cho phép bỏ qua bằng tham số URL.
2. **Bảo vệ vận hành khi chẩn đoán (`SCR-ENG-02`):** màn hình Live I/O chỉ đọc thanh ghi liên tục (`poll 250 ms`); các nút **ghi thử** (`Test LED`, `Test nhả chốt`) bị vô hiệu hóa nếu khay không ở trạng thái `MAINTENANCE` hoặc đang có phiên `W1`/`W4` (`lock_id = 1`).
3. **Quản trị người dùng (`SCR-ENG-03`):** tuân thủ nguyên tắc `Zero Hard-Delete` và `LAST_ADMIN_GUARD` của `W5`; ẩn vĩnh viễn mọi trường `pin_hash`, `password_hash`, `totp_secret_enc` khỏi JSON trả về UI.
4. **Xuất hộp đen chẩn đoán (`SCR-ENG-04`):** gói `.zip` tự động gồm `journalctl` 24h gần nhất, snapshot `/health/ready`, 5 ảnh lỗi gần nhất và bảng thông số phần cứng — **tự động che toàn bộ token, mật khẩu và secret** trước khi nén.
5. **Idle timeout:** tự đăng xuất phiên `ADMIN` sau `10 phút` không thao tác.

---

## 3. Ma trận Kiểm thử Nghiệm thu (`TC-UI-ENG-*`)

| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-UI-ENG-01` | Truy cập `PUBLISH vN` khi `DRY-RUN` chưa chạy hoặc còn tiêu chí đỏ | Nút khóa cứng và API trả lỗi `409`, giữ nguyên phiên bản `v(N-1)` |
| `TC-UI-ENG-02` | Bấm `ROLLBACK` về `v(N-1)` có `TOTP + Re-Auth` | Chuyển lại dưới `2s`, ghi diff vào `audit_logs` |
| `TC-UI-ENG-03` | Mở `Test nhả chốt` khi có công nhân đang giữ `lock_id=1` | Bị chặn `E401`, không gửi lệnh xuống PLC |
| `TC-UI-ENG-04` | Thực hiện `Restore DB` thiếu `TOTP` hoặc dùng file sai checksum | Từ chối `E302` / `E502`, DB đang chạy không bị ghi đè |
| `TC-UI-ENG-05` | Xuất hộp đen `.zip` và quét chuỗi secret mẫu | Không tồn tại `pin_hash`, `password_hash`, `totp_secret` hoặc bearer token trong zip |
| `TC-UI-ENG-06` | Không thao tác `SCR-ENG-03` quá `10 phút` | Phiên bị thu hồi trên server, buộc đăng nhập lại |
