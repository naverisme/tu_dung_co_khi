# Đặc tả con: Chụp Đồng bộ Camera & Kiểm định Chất lượng Ảnh (`camera/`)

> Tài liệu phát triển chi tiết cho trình điều khiển V4L2/libcamera thật trên Raspberry Pi 4 bổ sung cho [`camera_capture.py`](camera_capture.py).

---

## 1. Cấu hình Khóa Cảm biến Bắt buộc (V4L2 / libcamera)

| Tham số | Giá trị khóa | Kiểm chứng khi khởi động |
| :--- | :--- | :--- |
| `auto_exposure` | `1` (Manual Mode trên V4L2) / `False` | Đọc lại thanh ghi driver xác nhận ≠ `Auto` |
| `exposure_time_absolute` | Cố định theo profile tủ (vd `80–150` đơn vị) | Sai lệch `0` giữa các lần chụp |
| `auto_white_balance` | `0` (`False`) | Khóa cố định `white_balance_temperature` (vd `4500K–5000K`) |
| `focus_auto` | `0` (`False`) | Khóa `focus_absolute` tại cự ly khay (~`13–35 cm`) |
| `gain` | Cố định mức thấp (vd `0–4`) | Giảm nhiễu hạt trên vùng bọt xốp tối |

## 2. Trình tự Thời gian Chuẩn (Timing Budget)

```mermaid
sequenceDiagram
    participant FSM as "Session FSM"
    participant CAM as "LockedCameraCapturer"
    participant LED as "LED Controller"
    participant DEV as "V4L2 / libcamera"

    FSM->>CAM: "capture(purpose=AFTER)"
    CAM->>LED: "set_on(True)"
    Note over CAM,LED: "Cho on dinh quang thong: 100 ms"
    CAM->>DEV: "Xa bo dem: doc va bo 3 khung cu"
    CAM->>DEV: "Chup cum burst = 3 khung lien tiep"
    CAM->>LED: "set_on(False)"
    CAM->>CAM: "Median pixel + Laplacian var + mean_luma + SHA-256"
    CAM-->>FSM: "CapturedFrame hoac E105"
```

- **Tổng thời gian chụp 1 khung (Pi 4 @ 1080p USB/CSI):** mục tiêu `<= 450 ms` (chờ LED `100 ms` + xả/thu `~250 ms` + median/hash `~100 ms`).

## 3. Tiêu chí Đánh giá Chất lượng Ảnh (Gate trước Vision)

| Chỉ số | Công thức | Ngưỡng đạt | Hành động khi trượt |
| :--- | :--- | :---: | :--- |
| **Độ nét (`sharpness_var`)** | `cv2.Laplacian(gray, CV_64F).var()` | `>= 60.0` *(hiệu chỉnh lại khi lắp kính)* | `Retry-Once` sau `300 ms`; vẫn trượt → `E105` |
| **Độ sáng trung bình (`mean_luma`)** | `float(gray.mean())` | `[35.0, 220.0]` | Nghi hỏng đèn LED (`< 35`) hoặc lóa/hở cửa (`> 220`) → `E105` |
| **Tỷ lệ bão hòa sáng (`clip_hi_ratio`)** | `mean(gray >= 250)` | `<= 0.12` | Nghi ngược sáng / lóa toàn khung → `E105` |
| **Độ đồng nhất cụm `burst`** | `median(|frame_i - median|)` | `<= 12.0` | Nghi khay đang rung hoặc tay còn trong buồng → `Retry-Once` |

## 4. Ma trận Kiểm thử Nghiệm thu (`TC-CAM-*`)
| Mã TC | Kịch bản kiểm thử | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-CAM-01` | Bật `auto_exposure=True` hoặc `auto_white_balance=True` | Từ chối chụp fail-closed (`ValueError`/`E105`) |
| `TC-CAM-02` | Bơm `3` khung đen cũ trong ring-buffer trước khung chuẩn | Ảnh trả về bỏ sạch khung cũ, khớp `median` khung chuẩn |
| `TC-CAM-03` | Che tối ống kính (`mean_luma < 35`) | Trả cảnh báo chất lượng thấp, đèn LED đã tắt sạch sau khi lỗi |
| `TC-CAM-04` | Làm mờ Gaussian mạnh khung ảnh | `sharpness_var` dưới ngưỡng → kích `Retry-Once` |
| `TC-CAM-05` | Rút cáp camera giữa phiên | Đánh dấu camera lỗi tại `/health/ready=503`, không treo tiến trình |
| `TC-CAM-06` | Tính `SHA-256` trên 2 lần chạy cùng dữ liệu byte | Trùng khớp `100%` (tính xác định) |
