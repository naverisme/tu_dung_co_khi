# Đặc tả Camera & Đồng bộ Đèn LED (`src/tang_1_phan_cung/camera/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Đảm bảo mọi khung hình chụp gửi lên Tầng 2 đều có phơi sáng ổn định, không bị nhòe/ảnh cũ trong bộ đệm, có đồng bộ đèn buồng chụp và mã băm SHA-256 truy vết.
- **Ranh giới:** Chỉ điều khiển thiết bị chụp & LED; không chạy thuật toán nhận diện đồ vật hay khuôn mặt ở đây.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **`CameraCaptureConfig`:** khóa cứng `auto_exposure=False`, `auto_white_balance=False`, `auto_focus=False`, cố định `exposure_us`, `gain`, `focus_value`, `flush_frames`, `burst_count`.
- **Đầu ra:** `CapturedFrame` bất biến gồm ảnh BGR `np.ndarray`, `timestamp_utc`, `sha256`, `sharpness_var` (độ nét), `mean_luma`, `metadata`.

## 3. Logic Cốt lõi
1. **Fail-Closed nếu chưa khóa thông số:** nếu `auto_exposure` hoặc `auto_white_balance` còn bật → ném lỗi từ chối chụp ngay (tránh làm lệch mô hình màu Lab/bóng đổ).
2. **Đồng bộ LED buồng chụp:** bật đèn LED → chờ ổn định sáng (`80–150 ms`) → chụp → tắt đèn (hạn chế nhiễu ánh sáng xưởng và giảm nhiệt).
3. **Xả bộ đệm (Ring-Buffer Flush):** bỏ `flush_frames` khung cũ trong buffer V4L2/libcamera trước khi thu cụm `burst_count` ảnh.
4. **Lọc nhiễu bằng Median Burst:** lấy trung vị theo pixel qua cụm ảnh liên tiếp để triệt nhiễu cảm biến & rung nhẹ.

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    REQ["Yeu cau chup"] --> LOCK{"Da khoa AE/AWB/AF?"}
    LOCK -->|"Chua"| ERR["Tu choi fail-closed (E105)"]
    LOCK -->|"Roi"| LED["Bat LED + Cho on dinh"]
    LED --> FLUSH["Xa khung cu trong buffer"]
    FLUSH --> BURST["Chup cum N khung + Tinh Median"]
    BURST --> HASH["Tinh SHA-256 + Tat LED + Tra anh"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E105` | Chưa khóa AE/AWB/Gain | Từ chối chụp (`ValueError` fail-closed) |
| `E105` | Ảnh mờ / tối bất thường | Trả yêu cầu `Retry-Once` ở FSM; vẫn lỗi thì khóa khay |
| `E203` | Đứt kết nối `/dev/video*` | Đánh dấu camera lỗi trên `/health/ready` |

## 6. Cấu trúc File & Kiểm chứng
- `camera_capture.py` — `LockedCameraCapturer`, `GpioLedController`, `NoOpLedController`, `SyntheticCameraBackend`.
- `tests/test_camera_capture.py` — kiểm thử xả buffer, median burst và chặn AE/AWB mở.
- Chạy test: `python -m pytest src/tang_1_phan_cung/camera/tests/ -q`.
- Đặc tả con mức phát triển: [`dac_ta_chup_dong_bo_va_kiem_dinh_anh.md`](dac_ta_chup_dong_bo_va_kiem_dinh_anh.md) (`TC-CAM-01..06`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`dieu_khien_chup_va_led/`](dieu_khien_chup_va_led/README.md) — Khóa AE/AWB/AF và đồng bộ bật/tắt đèn LED buồng chụp.
- [`xu_ly_bo_dem_va_nhieu/`](xu_ly_bo_dem_va_nhieu/README.md) — Xả khung cũ trong buffer và lọc nhiễu bằng chụp cụm (Median Burst).
- [`kiem_dinh_chat_luong_anh/`](kiem_dinh_chat_luong_anh/README.md) — Kiểm độ nét, độ sáng, phát hiện ảnh mờ/tối và tạo mã băm SHA-256.
