# Đặc tả Giao tiếp PLC (`src/tang_1_phan_cung/plc/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Gom trọn code truyền/nhận tín hiệu Modbus với PLC, cấu hình địa chỉ thanh ghi, logic khóa liên động và kiểm thử tự động.
- **Ranh giới:** Không import Tầng 2/3/4 hoặc FastAPI. Linux/Python trên Pi 4 **không phải** Safety PLC — mọi tín hiệu an toàn tính mạng phải đấu cứng thẳng vào PLC.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **Nguyên tắc Đơn người ghi (Single-Writer):**
  - **PLC ghi → Pi chỉ ĐỌC (`FC02`/`FC04`):** `DI 0..7` (`THRU_BEAM_Z_CLEAR`, `E_STOP_OK`, `LIGHT_CURTAIN_OK`, `DOOR_CLOSED_SW`, `DOOR_OPEN_SW`, `TRAY_IN_POSITION`, `MOTOR_BUSY`, `PLC_READY`), `IR 0..5` (`CURRENT_TRAY_NO`, `PLC_STATE_CODE`, `PLC_FAULT_CODE`, `ACK_CMD_SEQ`, `ACK_RESULT_CODE`, `PLC_HEARTBEAT`).
  - **Pi ghi + Readback → PLC chỉ ĐỌC (`FC05`/`FC06`):** `COIL 1..4` (`VISION_INSPECTION_DONE`, `VISION_ALLOW_DOOR_CLOSE`, `VISION_ALLOW_ROTATION`, `LED_INSPECTION_ON`), `HR 0..5` (`TARGET_TRAY_NO`, `VISION_ERROR_CODE`, `INSPECTION_NONCE`, `PI_HEARTBEAT`, `CMD_OPCODE`, `CMD_SEQ`).
- **Kết quả xuất:** `PlcPublishReport(published, authorized_rotation, door_close_allowed, nonce, error_code, thru_beam_clear, calibration_status, watchdog_ok, readback_verified, state, reasons)`.

## 3. Logic Cốt lõi
1. **Cách ly & Hạn chế:** Modbus không mã hóa → dùng Ethernet tĩnh 1-1 riêng hoặc RS-485 cách ly quang, tách khỏi Internet/Wi-Fi.
2. **Watchdog & Nonce:** Nhịp tim `REG_HEARTBEAT` (`500 ms` trong `plc_bridge.py`; mục tiêu mở rộng 2 chiều `200 ms / 600 ms`), `REG_COMMAND_NONCE` tăng đơn điệu `1..65535` (không dùng `0`).
3. **Write-then-Readback:** Ghi 4 địa chỉ kiểm định → đọc ngược lại xác nhận khớp 100% → **mới** bật `COIL_INSPECTION_DONE`.
4. **Cổng AND an toàn cứng bên trong PLC:** `MOTOR_RUN = E_STOP_OK AND LIGHT_CURTAIN_OK AND DOOR_CLOSED_SW AND THRU_BEAM_Z_CLEAR AND PI_WATCHDOG_OK AND VISION_ALLOW_ROTATION`.
5. **Mở rộng `PlcWorker`:** 1 luồng sở hữu socket duy nhất, đọc gộp `50 ms`, reconnect giãn dần (`0.5s → 5s`), chỉ ghi log khi chuyển trạng thái.

### Trạng thái thực tế: Đã cài trong `plc_bridge.py` vs Mở rộng Giai đoạn 1 (`PlcWorker`)
| Hạng mục | Đã cài (`plc_bridge.py`) | Mở rộng Giai đoạn 1 (`PlcWorker`) |
| :--- | :--- | :--- |
| **Thanh ghi đã sử dụng** | `DI 0` (`THRU_BEAM`), `COIL 1..3`, `HR 1..3` | Đủ `DI 0..7`, `IR 0..5`, `COIL 1..4`, `HR 0..5` |
| **Watchdog** | `1` chiều (`watchdog_seconds = 0.5`) | `2` chiều (`200 ms` đảo bit / `600 ms` timeout) |
| **Điều khiển chuyển động** | Xuất quyền khóa liên động kiểm định | Đủ lệnh `MOVE_TRAY`, `OPEN_DOOR`, `CLOSE_DOOR`, `LOCK_ALL_SAFE` + `CMD_SEQ/ACK` |
| **Quản lý socket 24/7** | Gọi trực tiếp qua `transport` | `1` Worker Thread + `Queue` + đọc gộp `50 ms` + reconnect `0.5s → 5s` |

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    PI["Pi 4 — plc_bridge.py"] -->|"1. Kiem tra Watchdog + CALIBRATED"| CHK["Kiem tra dieu kien an toan"]
    CHK -->|"2. Doc DI0 (Thru-Beam Z)"| PLC["PLC Controller"]
    CHK -->|"3. Ghi HR1, HR2, COIL2, COIL3"| PLC
    PLC -->|"4. Doc nguoc Readback 4 dia chi"| RB{"Khop 100%?"}
    RB -->|"Co"| DONE["5. Bat COIL1 INSPECTION_DONE"]
    RB -->|"Khong"| FAIL["Khoa an toan (E207)"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E201` / `E202` | `E-Stop` hoặc rèm quang kích hoạt | PLC cắt motor cứng ngay lập tức |
| `E205` | `WATCHDOG_EXPIRED` / mất kết nối | Không xuất lệnh (`published=False`), khóa xoay |
| `E206` | `THRU_BEAM_Z_BLOCKED` | Chặn xoay (`authorized_rotation=False`, `error_code=104`) |
| `E207` | `READBACK_MISMATCH` | **Không bật** `COIL_INSPECTION_DONE` |
| `E105` | `UNVERIFIED_CALIBRATION` | Chặn xoay kể cả khi Vision trả `PASS` |

## 6. Cấu trúc File & Kiểm chứng
- `plc_bridge.py` — lõi hiện có (`InMemoryPlcTransport`, `PyModbusPlcTransport`, `PlcInterlockBridge`).
- `cau_hinh_plc.mau.json` — cấu hình mẫu IP/cổng/timeout và bản đồ thanh ghi `0-indexed`.
- `tests/test_plc_bridge.py` — kiểm thử Watchdog, chưa hiệu chỉnh, chắn tia Z và nhiễu Readback.
- Tài liệu chi tiết: [giao_tiep_plc.md](../../../docs/01_tang_1_phan_cung/giao_tiep_plc.md) · [plc_layer_architecture.drawio](../../../docs/00_kien_truc_tong_the/so_do/plc_layer_architecture.drawio).
- Đặc tả con mức phát triển: [`dac_ta_plc_worker_va_giao_thuc.md`](dac_ta_plc_worker_va_giao_thuc.md) (`TC-PLC-01..08`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`bao_mat_va_cach_ly/`](bao_mat_va_cach_ly/README.md) — Cách ly mạng vật lý, whitelist IP, nguyên tắc đơn người ghi.
- [`logic_bat_tay_va_watchdog/`](logic_bat_tay_va_watchdog/README.md) — Hàng đợi lệnh đơn luồng, bắt tay `CMD_SEQ/ACK`, Watchdog và Readback.
- [`cau_hinh_va_mo_phong/`](cau_hinh_va_mo_phong/README.md) — Ánh xạ thanh ghi linh hoạt theo dòng PLC và chế độ mô phỏng.
