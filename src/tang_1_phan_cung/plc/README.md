# Giao tiếp Truyền thông & Khóa liên động PLC (`plc/`)

Thư mục này gom trọn **code thực thi + cấu hình mẫu + kiểm thử + sơ đồ luồng dữ liệu** của việc truyền và nhận tín hiệu với PLC.

```mermaid
flowchart LR
    PI["Pi 4 — plc_bridge.py"] -->|"GHI + Readback: Coil 1..4, HR 0..5"| PLC["PLC Controller"]
    PLC -->|"CHI DOC: DI 0..7, IR 0..5 (doc gop 50ms)"| PI
```

## Bản đồ file & vai trò (xem nhanh)

| Thành phần | Vị trí | Nhiệm vụ cụ thể |
| :--- | :--- | :--- |
| **Nhận dữ liệu từ PLC** (`PLC → Pi`) | [`plc_bridge.py`](plc_bridge.py) | Đọc tín hiệu an toàn `DI` (tia quang trục Z `DISCRETE_THRU_BEAM_CLEAR`, lộ trình mở rộng `E-Stop`, `Light Curtain`, công tắc cửa) và thanh ghi `IR` (`ACK_CMD_SEQ`, `PLC_HEARTBEAT`) |
| **Truyền dữ liệu xuống PLC** (`Pi → PLC`) | [`plc_bridge.py`](plc_bridge.py) | Ghi `REG_HEARTBEAT`, `REG_COMMAND_NONCE`, `REG_ERROR_CODE`, `COIL_DOOR_CLOSE_ALLOWED`, `COIL_CAROUSEL_ROTATION` → **đọc ngược lại xác thực (Readback)** → mới bật `COIL_INSPECTION_DONE` |
| **Logic bảo mật & bắt tay** | [`plc_bridge.py`](plc_bridge.py) | Watchdog `500 ms`, kiểm tra `calibration_status == "CALIBRATED"`, chặn xoay khi `thru_beam_clear == False`, Single-Writer tách vùng đọc/ghi |
| **Cấu hình mẫu** | [`cau_hinh_plc.mau.json`](cau_hinh_plc.mau.json) | IP, cổng, timeout và bản đồ địa chỉ `0-indexed` đầy đủ (`DI 0..7`, `IR 0..5`, `COIL 1..4`, `HR 0..5`) |
| **Kiểm thử tự động** | [`tests/test_plc_bridge.py`](tests/test_plc_bridge.py) | Test Watchdog hết hạn, chưa hiệu chỉnh, chắn tia Z và nhiễu Readback |

## Tài liệu lý thuyết & Sơ đồ chi tiết
- **Đặc tả chi tiết & sequence diagram:** [giao_tiep_plc.md](../../../docs/01_tang_1_phan_cung/giao_tiep_plc.md)
- **Sơ đồ đồ họa mở bằng diagrams.net:** [plc_layer_architecture.drawio](../../../docs/00_kien_truc_tong_the/so_do/plc_layer_architecture.drawio)
