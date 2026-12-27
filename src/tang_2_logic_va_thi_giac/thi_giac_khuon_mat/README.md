# Thị giác Khuôn mặt (`thi_giac_khuon_mat/`)

Kênh xác thực người dùng **tùy chọn, phụ trợ** đứng sau kênh chính **RFID/QR + PIN**.

- Mặc định **TẮT** (`DisabledFaceVerifier`, fail-closed) để đảm bảo ổn định xưởng cơ khí (khẩu trang, kính bảo hộ, dầu mỡ, ngược sáng) và tiết kiệm RAM/CPU trên Raspberry Pi 4.
- Nếu bật sau này, **bắt buộc chạy tuần tự khi cửa tủ đã đóng** và giải phóng mô hình trước khi chạy `thi_giac_do_vat/`.
- Cấm import `thi_giac_do_vat/`, Tầng 1, Tầng 3 hoặc Tầng 4.
- `adapter.py` — Hợp đồng `FaceVerificationResult`, `FaceVerifier` và `DisabledFaceVerifier`.
- `tests/` — `test_thi_giac_khuon_mat.py`.
