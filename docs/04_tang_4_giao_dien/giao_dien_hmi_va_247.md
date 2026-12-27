# Tầng 4 — Giao diện Người-Máy Công nghiệp (HMI) & Vận hành 24/7 trên Pi 4

## 1. So sánh 2 Kiến trúc HMI (Lõi 3 tầng dưới giữ nguyên 100%)

| Tiêu chí | **Phương án A: Native HMI (`PySide6 / Qt6` + Internal IPC)** | **Phương án B: Local Web App (FastAPI + HTML/JS offline)** |
| :--- | :--- | :--- |
| **Mở cổng HTTP API** | Không cần (`0` cổng mạng mở) | Cần `127.0.0.1` (+ HTTPS LAN nếu dùng Admin từ xa) |
| **RAM tiêu thụ trên Pi 4** | **Rất nhẹ (~180–230 MB cả app + Vision + HMI)** | Nặng hơn (~450–650 MB vì nuôi thêm Chromium Kiosk) |
| **Hiển thị cảm ứng & Camera** | Rất mượt (60 FPS, vẽ thẳng NumPy lên Widget) | Trung bình (nén MJPEG/WebSocket qua loopback) |
| **Quản trị từ xa qua LAN** | Cần bật thêm Northbound Gateway nhẹ nếu cần | Sẵn có ngay qua trình duyệt LAN |

**Khuyến nghị:** Tủ đóng hộp độc lập → chọn **Phương án A**. Nếu bắt buộc cho Quản đốc/Kỹ sư ngồi máy tính LAN → giữ nguyên lõi **không phụ thuộc HTTP bên trong**, chỉ gắn thêm cổng Web Admin mỏng ở rìa ngoài.

---

## 2. Đặc tả 3 Màn hình Tách biệt theo Vai trò (Khớp thư mục `src/tang_4_giao_dien/`)

1. **Operator HMI ([`kiosk_cong_nhan/`](../../src/tang_4_giao_dien/kiosk_cong_nhan/README.md)):** Nút cảm ứng lớn (`≥ 56–64 px`), bàn phím số ảo, 4 màn hình tuyến tính (`Quẹt thẻ` → `Chọn đồ` → `Mở/đóng cửa + đếm ngược` → `Xanh PASS / Đỏ hốc lỗi`). Tự đăng xuất sau `30–45s`.
2. **Supervisor HMI ([`giam_sat_quan_doc/`](../../src/tang_4_giao_dien/giam_sat_quan_doc/README.md)):** Hộp thư sai lệch kèm ảnh so sánh `Before / After / Overlay`, danh sách người giữ đồ quá hạn, form giải tỏa có lý do bắt buộc + Re-Auth, xuất CSV/PDF.
3. **Engineer / Maintenance HMI ([`ky_su_setup_va_bao_tri/`](../../src/tang_4_giao_dien/ky_su_setup_va_bao_tri/README.md)):** Setup Wizard (`DRAFT → DRY-RUN → PUBLISH / ROLLBACK`), **màn hình chẩn đoán I/O trực tiếp** (`DI0..DI7`, test đèn LED, live camera + tọa độ 4 AprilTag), quản trị user, sao lưu & sức khỏe Pi 4.
4. **Bảng kiểm chứng & mô phỏng ([`bang_kiem_chung_va_mo_phong/`](../../src/tang_4_giao_dien/bang_kiem_chung_va_mo_phong/README.md)):** Đang hoạt động — gồm API, giao diện offline, 11 kịch bản giả lập Pi 4 và script đóng gói `export_rpi4_bundle.py`.

---

## 3. Danh mục Vận hành 24/7 trên Raspberry Pi 4 (Appliance Hardening)

| Hạng mục | Giải pháp chuẩn công nghiệp |
| :--- | :--- |
| **Chống hỏng OS khi rút điện ngang** | Cấu hình phân vùng `/` ở chế độ **Read-Only (`OverlayFS`)**, chỉ `/var/lib/cabinet` cho phép ghi |
| **Tự hồi phục khi treo cứng** | Kích hoạt Hardware Watchdog `BCM2711` (`/dev/watchdog`) + `systemd` service restart |
| **Chuẩn thời gian ngoại tuyến** | Gắn mạch đồng hồ **RTC `DS3231`** + `chrony` (NTP khi có mạng) để không nhảy giờ về năm 1970 |
| **Khóa bảo mật OS** | Tách user Linux (`cabinet` vs `kiosk`, không `sudo`), khóa cổng USB lạ bằng **USBGuard**, tường lửa `nftables` chặn mặc định |
| **Tự bảo trì dữ liệu (`Housekeeping`)** | `systemd timer` chạy `WAL checkpoint`, online `sqlite3.backup()` + `PRAGMA integrity_check`, xoay vòng ảnh `PASS_30D`, cảnh báo `SoC > 75°C` |
| **Chẩn đoán sự cố nhanh (Black-Box)** | Nút xuất 1 gói `.zip` gồm log sự kiện, ảnh lỗi gần nhất, thông số PLC/Camera (đã che secret) |
| **Cập nhật an toàn có hoàn nguyên** | Gói cập nhật ký số `Ed25519` nạp qua USB/LAN vào khe `A/B`; nếu không qua được `POST` trong `30s` tự lùi về bản cũ |
| **Tích hợp ERP/MES tùy chọn** | Ghi sự kiện vào bảng `sync_outbox` trong SQLite trước; mất mạng vẫn vận hành 100%, có mạng tự đẩy đồng bộ |
