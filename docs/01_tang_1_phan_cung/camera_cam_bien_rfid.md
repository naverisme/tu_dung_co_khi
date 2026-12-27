# Tầng 1 — Camera, Cảm biến, RFID & Cabinet I/O

- **Mã tham chiếu hiện có:** [`src/tang_1_phan_cung/camera/camera_capture.py`](../../src/tang_1_phan_cung/camera/camera_capture.py) · [`src/tang_2_logic_va_thi_giac/thi_giac_khuon_mat/`](../../src/tang_2_logic_va_thi_giac/thi_giac_khuon_mat/README.md)

---

## 1. Camera & Đồng bộ Đèn chiếu sáng (`LockedCameraCapturer`)

| Thành phần | Quy định kỹ thuật | Lý do thực tế |
| :--- | :--- | :--- |
| **Khóa thông số cảm biến** | Khóa cứng `AE` (phơi sáng), `AWB` (cân bằng trắng), `AF` (lấy nét), `Gain` | Ngăn hiện tượng khung hình tự sáng/tối làm sai lệch thuật toán so màu & phát hiện bóng đổ |
| **Đèn LED buồng chụp** | Bật LED → chờ ổn định sáng (`~80–150 ms`) → chụp → tắt LED | Loại bỏ ảnh hưởng ánh sáng xưởng biến thiên theo giờ/đèn trần |
| **Xả bộ đệm (Ring-Buffer Flush)** | Bỏ `2–4` khung hình cũ trong buffer V4L2/libcamera trước khi lấy ảnh chính | Tránh đọc phải ảnh cũ chụp từ lúc cửa chưa đóng kín |
| **Burst Median & Chất lượng ảnh** | Kiểm tra độ nét (Laplacian variance) và độ sáng trung bình; tính SHA-256 gắn vào `evidence_files` | Loại khung hình mờ do khay còn rung nhẹ trước khi chuyển vào Vision |

---

## 2. Xác thực Người dùng (`IdentityAdapter`)

- **Kênh chính (bắt buộc):** **RFID (HID/Serial/Wiegand) hoặc QR + mã PIN 4–6 số.** Xác định 100%, phản hồi `< 5 ms`, không bị ảnh hưởng bởi khẩu trang, kính bảo hộ, dầu mỡ hay ngược sáng trong xưởng cơ khí.
- **Kênh phụ tùy chọn (Face AI):** chỉ kích hoạt lúc xác thực người **khi tủ đang đóng**, giải phóng/dừng hẳn trước khi chạy Vision kiểm tra khay. **Tuyệt đối không chạy song song** với lõi kiểm soát vật trên Raspberry Pi 4 (tránh quá tải RAM và nóng SoC). Luôn có fallback về PIN/thẻ.

---

## 3. Cảm biến Tải trọng (`LoadCell` — Hốc `BULK_BIN`)

- **Phần cứng điển hình:** `NAU7802` / `HX711` hoặc module cân qua Modbus.
- **Nhiệm vụ phần mềm:**
  - Lọc trung vị (median filter) chống rung cơ khí từ khung tủ xoay.
  - Hỗ trợ `Zero / Tare` khi Setup khay rỗng và theo dõi trôi điểm không (zero-drift).
  - Lượng tử hóa ra số lượng nguyên `round(delta_weight_g / unit_weight_g)` kèm vùng chết an toàn; nếu trọng lượng nằm lơ lửng giữa `k` và `k+1` (sai số quá ngưỡng) → trả `REVIEW_REQUIRED` (`E105`).

---

## 4. Cabinet I/O, Môi trường & UPS

- **Đèn tháp 3 màu & Còi (`Stack Light / Buzzer`):** Xanh (`READY/PASS`), Vàng (`SELF_FIX/MAINTENANCE`), Đỏ + Còi (`HAZARD/ESTOP/LOCKED`).
- **Giám sát nhiệt độ tủ & CPU Pi 4:** đọc `/sys/class/thermal/thermal_zone0/temp`, phát cảnh báo sớm khi `SoC > 75°C` (nguy cơ thermal throttling làm chậm Vision).
- **Tín hiệu mất điện lưới (`UPS_POWER_FAIL`):** phát sự kiện ưu tiên cao lên Event Bus để FSM ngừng mở cửa mới, đóng phiên an toàn, thực hiện `WAL checkpoint` trước khi ngắt nguồn có kiểm soát.
