# Đặc tả con: LoadCell, Đèn tháp, Nhiệt độ Pi 4 & UPS (`cam_bien/`)

> Đặc tả phát triển chi tiết cho gói [`src/tang_1_phan_cung/cam_bien/`](README.md) (`nau7802.py`, `stack_light.py`, `ups_monitor.py`, `sim_sensors.py`).

---

## 1. Quy trình Đọc Cân `LoadCell` (`BULK_BIN`)

```text
1. Chờ khay dừng ổn định >= 300 ms (MOTOR_BUSY == 0)
2. Thu N = 11 mẫu liên tiếp (tần số 10–40 SPS)
3. median_g = median(samples), sigma_g = std(samples)
4. Nếu sigma_g > 0.15 * unit_weight_g -> báo rung chưa tắt, chờ 300 ms đọc lại 1 lần
5. Vẫn nhiễu -> trả lỗi E105 (REVIEW_REQUIRED), không chốt số lượng
6. Tính net_g = median_g - tare_g; truyền vào LoadCellReading với tolerance_fraction = 0.25
```

- **Theo dõi trôi điểm không (`Zero-Drift`):** khi hốc rỗng được kiểm chứng bằng thị giác mà `|net_g| > 0.5 * unit_weight_g` → phát cảnh báo yêu cầu kỹ sư `Tare` lại.

## 2. Bảng Trạng thái Đèn tháp 3 Màu & Còi Buzzer

| Trạng thái hệ thống | Xanh | Vàng | Đỏ | Còi Buzzer |
| :--- | :---: | :---: | :---: | :--- |
| `IDLE / READY` | Sáng cố định | Tắt | Tắt | Im |
| `COMMIT_PASS` | Nhấp nháy `3s` | Tắt | Tắt | `1` tiếng bíp ngắn (`150 ms`) |
| `SELF_FIX_LOOP` / `MAINTENANCE` | Tắt | Sáng cố định | Tắt | `2` tiếng ngắn nhắc nhở |
| `DOOR_TIMEOUT (>120s)` | Tắt | Nhấp nháy `1 Hz` | Tắt | `1` tiếng mỗi `5s` |
| `HAZARD` / `FOD` / `LOCKED_DISCREPANCY` | Tắt | Tắt | Nhấp nháy `2 Hz` | `3` tiếng dài |
| `E_STOP` / `UPS_CRITICAL` | Tắt | Tắt | Sáng cố định | Kêu liên tục (cho tới khi tắt/reset) |

## 3. Giám sát Nhiệt độ SoC Pi 4 & Tắt Nguồn Sạch UPS

- **Poll nhiệt độ `/sys/class/thermal/thermal_zone0/temp` mỗi `10s`:**
  - `< 75°C`: bình thường.
  - `75–82°C`: cảnh báo vàng `TEMP_HIGH` trên `SCR-ENG-04`.
  - `> 82°C`: cảnh báo đỏ `TEMP_CRITICAL` (CPU có nguy cơ throttling, kiểm tra quạt/tản nhiệt).
- **Xử lý mất điện lưới (`UPS_POWER_FAIL`, debounce `500 ms`):**
  1. Từ chối mọi yêu cầu `IDLE → AUTHENTICATED` mới.
  2. Nếu đang có phiên mở dở, giữ nguyên `active_sessions` để lần bật lại chạy `BOOT_RECOVERY` khóa an toàn.
  3. Chạy `PRAGMA wal_checkpoint(TRUNCATE)` và đóng kết nối DB sạch.
  4. Phát `SAFE_SHUTDOWN` nếu pin UPS `< 20%` hoặc duy trì mất điện quá `60s`.

## 4. Ma trận Kiểm thử Nghiệm thu (`TC-SEN-*`)
| Mã TC | Kịch bản kiểm thử | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-SEN-01` | Bơm `11` mẫu cân có `2` gai nhiễu lớn | Median lọc sạch gai, số nguyên khớp chính xác |
| `TC-SEN-02` | `sigma_g = 0.30 * unit_weight_g` liên tục | Trả `E105` sau `1` lần đọc lại |
| `TC-SEN-03` | Hốc rỗng nhưng `net_g = 0.7 * unit_weight_g` | Phát cảnh báo `ZERO_DRIFT` |
| `TC-SEN-04` | Giả lập `SoC = 78°C` và `84°C` | Đúng mức cảnh báo vàng / đỏ |
| `TC-SEN-05` | Chập chờn tín hiệu UPS `200 ms` | Bị lọc debounce, không tắt nhầm tủ |
| `TC-SEN-06` | Mất điện UPS `> 500 ms` | Khóa phiên mới, chạy `wal_checkpoint` sạch |
