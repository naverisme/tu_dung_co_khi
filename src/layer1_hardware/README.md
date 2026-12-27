# Tầng 1 — Điều khiển Phần cứng & Thiết bị (`layer1_hardware/`)

Chịu trách nhiệm giao tiếp trực tiếp với toàn bộ phần cứng trong tủ cơ khí (hoặc bộ giả lập tương đương). **Cấm import Tầng 2, Tầng 3, Tầng 4 hoặc FastAPI.**

## Cấu trúc thư mục
- [`plc/plc_bridge.py`](plc/plc_bridge.py) — Cầu nối khóa liên động PLC Modbus (Watchdog 500 ms, Nonce, Thru-Beam Z, Write-then-Readback, `InMemoryPlcTransport`, `PyModbusPlcTransport`).
- [`camera/camera_capture.py`](camera/camera_capture.py) — Điều khiển camera khóa phơi sáng/cân bằng trắng/gain/focus, đồng bộ đèn LED buồng chụp và xả ring-buffer.
- [`identity/`](identity/) — Khung mở rộng đầu đọc thẻ **RFID / QR + PIN** (và tùy chọn Face AI chạy tuần tự).
- [`sensors/`](sensors/) — Khung mở rộng cân `LoadCell` (`NAU7802`/`HX711`), đèn tháp, còi báo, cảm biến nhiệt độ Pi 4 và tín hiệu UPS mất điện.

## Tài liệu liên quan
- [PLC: Bảo mật • Logic • Lựa chọn](../../docs/software/01-hardware-layer/plc-communication.md)
- [Camera, Cảm biến & RFID](../../docs/software/01-hardware-layer/camera-sensors-rfid.md)
