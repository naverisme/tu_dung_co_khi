# Đặc tả Cảm biến & I/O Tủ (`src/tang_1_phan_cung/cam_bien/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Giao tiếp với cảm biến cân tải trọng cho hốc linh kiện rời (`BULK_BIN`), đèn tháp 3 màu, còi báo, cảm biến nhiệt độ tủ/SoC Pi 4 và tín hiệu nguồn dự phòng UPS.
- **Ranh giới:** Chỉ cung cấp số đo thô/đã lọc nhiễu và điều khiển đèn/còi. Không thay thế khóa liên động an toàn cứng của PLC.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **Cân tải trọng (`LoadCell`):** `NAU7802`/`HX711` hoặc Modbus → xuất `LoadCellReading` (`delta_weight_g`, `unit_weight_g`, `noise_sigma_g`).
- **Nhiệt độ & Nguồn:** `soc_temp_c` (đọc từ `/sys/class/thermal/thermal_zone0/temp`), `ups_on_battery` (`bool`), `ups_low_battery` (`bool`).
- **Đèn tháp / Còi:** trạng thái `GREEN` (`READY/PASS`), `YELLOW` (`SELF_FIX/MAINTENANCE`), `RED_BUZZ` (`HAZARD/ESTOP/LOCKED`).

## 3. Logic Cốt lõi
1. **Lọc rung cơ khí (Median Filter):** thu mẫu cân sau khi khay dừng ổn định để triệt rung khung tủ xoay.
2. **Hiệu chỉnh Zero/Tare & phát hiện trôi điểm không:** lưu độ lệch chuẩn `noise_sigma_g`; nếu trôi quá ngưỡng thì yêu cầu Setup lại.
3. **Giám sát nhiệt độ Pi 4:** cảnh báo sớm khi `SoC > 75°C` trước khi CPU bị giảm xung (thermal throttling).
4. **Phản ứng mất điện lưới (`UPS_POWER_FAIL`):** phát sự kiện ưu tiên cao để FSM ngừng mở cửa mới và thực hiện `WAL checkpoint` trước khi tắt nguồn sạch.

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    HW["NAU7802 / Thermal / UPS GPIO"] --> FILT["Loc rung Median + Zero/Tare"]
    FILT --> PUB["Phat su kien / LoadCellReading"]
    PUB -->|"UPS_POWER_FAIL"| SAFE["Ngung mo phien -> WAL Checkpoint -> Tat sach"]
    PUB -->|"SoC > 75C"| WARN["Canh bao tren Ky su HMI"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E105` | Trọng lượng nằm lơ lửng giữa `k` và `k+1` | Chuyển `REVIEW_REQUIRED`, không tự chốt số lượng |
| `E203` | Cảm biến cân mất phản hồi / quá tải | Khóa hốc `BULK_BIN` chờ kiểm tra |
| `E409` | Tín hiệu UPS sắp cạn pin | Khóa phiên an toàn, flush SQLite ngay |

## 6. Cấu trúc File & Kiểm chứng
- `__init__.py` — khung gói mở rộng.
- Kế hoạch mở rộng (Giai đoạn 1–2 trong [LO_TRINH.md](../../../docs/LO_TRINH.md)): thêm driver `nau7802.py`, `stack_light.py`, `ups_monitor.py`, `sim_sensors.py` và thư mục `tests/`.
