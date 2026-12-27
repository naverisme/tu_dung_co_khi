# Thành phần Con: Xác thực Khuôn mặt 1-1 (Tùy chọn) (`src/tang_2_logic_va_thi_giac/thi_giac_khuon_mat/xac_thuc_khuon_mat/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Xác minh lại đúng chủ thẻ trước khi mở cửa tủ theo chế độ phụ trợ an toàn, tuyệt đối không làm tràn bộ nhớ Pi 4.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_2_logic_va_thi_giac/thi_giac_khuon_mat/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Mã `user_id` từ bước quẹt thẻ, ảnh chụp từ camera phụ khi cửa tủ còn đóng.
- **Đầu ra:** Kết quả `FaceVerificationResult(verified, user_id, confidence, reason)`.

## 3. Logic Cốt lõi (Sơ khai)
1. Chỉ so khớp 1-1 với đúng chủ thẻ vừa quẹt; không chạy quét tìm kiếm 1-N.
2. Chạy tuần tự khi cửa đang đóng và giải phóng RAM mô hình ngay trước khi chạy thị giác đồ vật.
3. Mặc định `Fail-Closed` và giữ đường lùi về RFID/PIN nếu công nhân đeo khẩu trang/kính bảo hộ.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Đã quẹt thẻ + cửa đóng"] --> B["Nạp model & so khớp 1-1"]
    B --> C["Giải phóng RAM ngay"]
    C --> D["Vào phiên hoặc fallback PIN"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Điểm thấp / nghi giả` | Không khớp chủ thẻ hoặc chất lượng ánh sáng kém | Từ chối (`E301`), cho phép chuyển sang xác thực PIN |
| `Tính năng đang tắt` | Chưa nạp mô hình hoặc cấu hình tắt mặc định | Trả `verified=False` an toàn, không tự cho qua |

## 6. Điểm Mở để Bạn Quyết định
- Nếu xác thực khuôn mặt trượt (ví dụ do khẩu trang/bụi), bạn cho phép rớt về PIN ngay hay báo quản đốc?
- Bạn có cần kiểm tra chống giả ảnh in/điện thoại (`liveness`) hay chấp nhận mức cơ bản vì đã có thẻ + PIN?
- Thời gian tối đa cho phép bước kiểm mặt trước khi bỏ qua về PIN là mấy giây?
