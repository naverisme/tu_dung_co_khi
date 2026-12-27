# Đặc tả Cảm biến & I/O Tủ (`src/tang_1_phan_cung/cam_bien/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Giao tiếp với cảm biến cân tải trọng cho hốc linh kiện rời (`BULK_BIN`), đèn tháp 3 màu, còi báo, cảm biến nhiệt độ tủ/SoC Pi 4 và tín hiệu nguồn dự phòng UPS.
- **Ranh giới:** Chỉ cung cấp số đo thô/đã lọc nhiễu và điều khiển đèn/còi. Không thay thế khóa liên động an toàn cứng của PLC.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **Cân tải trọng (`LoadCell`):** `NAU7802`/`HX711` hoặc Modbus → xuất `LoadCellReading` (`delta_weight_g`, `unit_weight_g`, `noise_sigma_g`).
- **Nhiệt độ & Nguồn:** `soc_temp_c` (đọc từ `/sys/class/thermal/thermal_zone0/temp`), `ups_on_battery` (`bool`), `ups_low_battery` (`bool`).
- **Đèn tháp / Còi:** trạng thái `GREEN` (`READY/PASS`), `YELLOW` (`SELF_FIX/MAINTENANCE`), `RED_BUZZ` (`HAZARD/ESTOP/LOCKED`).

## 3. Logic Cốt lõi
1. **Lọc rung cơ khí (Median Filter `N=11` mẫu):** thu sau khi khay dừng `≥ 300 ms`; chỉ chốt số lượng khi độ lệch chuẩn cửa sổ `noise_sigma_g <= 0.15 × unit_weight_g` và vùng chết `±0.25 × unit_weight_g`.
2. **Hiệu chỉnh Zero/Tare & phát hiện trôi điểm không:** cảnh báo yêu cầu hiệu chuẩn lại khi độ trôi nền vượt `±0.5 × unit_weight_g`.
3. **Giám sát nhiệt độ Pi 4 (poll `10s/lần`):** cảnh báo vàng tại `SoC > 75°C`, cảnh báo đỏ tại `SoC > 82°C` (nguy cơ thermal throttling làm chậm Vision).
4. **Phản ứng mất điện lưới (`UPS_POWER_FAIL`, debounce `500 ms`):** phát sự kiện ưu tiên cao để FSM ngừng mở cửa mới và thực hiện `PRAGMA wal_checkpoint(TRUNCATE)` trước khi tắt nguồn sạch.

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
- Đặc tả con mức phát triển: [`dac_ta_loadcell_va_giam_sat_ups.md`](dac_ta_loadcell_va_giam_sat_ups.md) (`TC-SEN-01..06`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`can_tai_trong/`](can_tai_trong/README.md) — Đọc LoadCell cho hốc linh kiện rời, lọc rung và hiệu chỉnh điểm không (Tare).
- [`den_thap_va_coi/`](den_thap_va_coi/README.md) — Điều khiển đèn tháp 3 màu và nhịp còi cảnh báo theo trạng thái tủ.
- [`giam_sat_nhiet_va_ups/`](giam_sat_nhiet_va_ups/README.md) — Theo dõi nhiệt độ SoC Pi 4 và sự kiện mất điện lưới từ UPS.
