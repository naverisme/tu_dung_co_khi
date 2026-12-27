# Đặc tả Thị giác Khuôn mặt (`src/tang_2_logic_va_thi_giac/thi_giac_khuon_mat/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Cung cấp kênh xác thực sinh trắc học **phụ trợ, tùy chọn** đứng sau kênh xác thực chính **RFID/QR + PIN**.
- **Ranh giới:** **Cấm** import `thi_giac_do_vat/`, Tầng 1, Tầng 3, Tầng 4 hoặc FastAPI.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **`FaceVerificationResult(frozen=True)`:** `verified: bool`, `user_id: str | None`, `confidence: float`, `reason: str`.
- **`FaceVerifier(Protocol)`:** hàm `verify(frame_bgr) -> FaceVerificationResult`.
- **Mặc định hệ thống:** `DisabledFaceVerifier` (luôn trả `verified=False`, `reason="FACE_AUTH_DISABLED_USE_RFID_PIN"`).

## 3. Logic Cốt lõi
1. **Không thay thế RFID/PIN:** môi trường xưởng cơ khí có khẩu trang, kính bảo hộ, dầu mỡ và ngược sáng khiến Face AI có tỷ lệ từ chối sai cao → luôn giữ fallback PIN/thẻ.
2. **Chạy tuần tự tuyệt đối trên Pi 4:** nếu bật sau này, chỉ được nạp mô hình và chạy lúc cửa tủ đã đóng (trước khi mở phiên); **giải phóng bộ nhớ ngay** trước khi chạy `thi_giac_do_vat/` để tránh quá tải RAM và nóng SoC.
3. **Fail-Closed:** chưa nạp model hoặc độ tin cậy dưới ngưỡng đều trả `verified=False`.

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    CARD["Buoc 1: RFID + PIN tai tu"] --> CFG{"Co bat Face AI?"}
    CFG -->|"Khong (mac dinh)"| OK["Vao phien ngay"]
    CFG -->|"Co (chay tuan tu)"| VER["FaceVerifier.verify(frame)"]
    VER -->|"verified=True"| REL["Giai phong RAM -> Vao phien"]
    VER -->|"verified=False"| FB["Fallback PIN / Tu choi (E301)"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E301` | Khuôn mặt không khớp hoặc `FACE_AUTH_DISABLED` | Từ chối xác thực, chuyển về fallback RFID/PIN |
| `E105` | Chưa có file model / ánh sáng ngược quá mức | Fail-closed, không tự cho qua |

## 6. Cấu trúc File & Kiểm chứng
- `adapter.py` — `FaceVerificationResult`, `FaceVerifier`, `DisabledFaceVerifier`.
- `tests/test_thi_giac_khuon_mat.py` — kiểm thử hành vi fail-closed mặc định.
- Đặc tả con mức phát triển: [`dac_ta_dang_ky_va_xac_thuc_khuon_mat.md`](dac_ta_dang_ky_va_xac_thuc_khuon_mat.md) (`TC-FACE-01..06`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`dang_ky_khuon_mat/`](dang_ky_khuon_mat/README.md) — Thu ảnh mẫu, kiểm cổng chất lượng và lưu vector đặc trưng mã hóa.
- [`xac_thuc_khuon_mat/`](xac_thuc_khuon_mat/README.md) — Xác minh 1-1 phụ trợ sau RFID/PIN, chạy tuần tự và giải phóng RAM.
- [`huy_du_lieu_sinh_trac/`](huy_du_lieu_sinh_trac/README.md) — Xóa sạch dữ liệu sinh trắc khi nhân viên nghỉ việc hoặc rút đồng ý.
