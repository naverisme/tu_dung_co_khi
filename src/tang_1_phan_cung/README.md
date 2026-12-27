# Tầng 1 — Điều khiển Phần cứng & Thiết bị (`tang_1_phan_cung/`)

Mọi driver, file cấu hình mẫu, và kiểm thử của phần cứng đều **nằm gọn trong chính thư mục của nó**. **Cấm import Tầng 2, Tầng 3, Tầng 4 hoặc FastAPI.**

- [`plc/`](plc/) — `plc_bridge.py` (Watchdog, Nonce, Thru-Beam Z, Write-then-Readback), `cau_hinh_plc.mau.json`, `tests/test_plc_bridge.py`.
- [`camera/`](camera/) — `camera_capture.py` (khóa AE/AWB/AF/Gain, đồng bộ LED, xả ring-buffer), `tests/test_camera_capture.py`.
- [`xac_thuc_the/`](xac_thuc_the/) — Khung mở rộng đầu đọc thẻ **RFID / QR + PIN**.
- [`cam_bien/`](cam_bien/) — Khung mở rộng cân `LoadCell`, đèn tháp, còi báo, nhiệt độ Pi 4 và UPS.

Tài liệu: [Giao tiếp PLC](../../docs/01_tang_1_phan_cung/giao_tiep_plc.md) · [Camera, Cảm biến & RFID](../../docs/01_tang_1_phan_cung/camera_cam_bien_rfid.md).
