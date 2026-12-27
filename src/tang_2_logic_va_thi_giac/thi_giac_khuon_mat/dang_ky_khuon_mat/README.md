# Thành phần Con: Đăng ký Mẫu Khuôn mặt (Tùy chọn) (`src/tang_2_logic_va_thi_giac/thi_giac_khuon_mat/dang_ky_khuon_mat/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Quản lý việc thu thập mẫu sinh trắc học ban đầu khi người dùng đồng ý sử dụng thêm lớp xác thực phụ sau thẻ RFID/PIN.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_2_logic_va_thi_giac/thi_giac_khuon_mat/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Tài khoản `ADMIN` đã `Re-Auth`, xác nhận đồng ý (`consent`) và ảnh chụp chính diện.
- **Đầu ra:** Vector đặc trưng đã mã hóa gắn với `user_id` và `model_version` (không lưu ảnh mặt thô vĩnh viễn).

## 3. Logic Cốt lõi (Sơ khai)
1. Mặc định tính năng khuôn mặt đang tắt; chỉ kích hoạt khi cấu hình rõ ràng và có đồng ý bằng văn bản.
2. Kiểm tra cổng chất lượng: đúng 1 khuôn mặt, đủ sáng, không mờ, không che chắn quá mức.
3. Xóa ảnh thô sau khi trích xuất thành công để giảm thiểu rủi ro lộ lọt dữ liệu cá nhân.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["ADMIN + consent"] --> B["Chụp ảnh & kiểm chất lượng"]
    B --> C["Trích vector đặc trưng"]
    C --> D["Mã hóa lưu DB & xóa ảnh thô"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Ảnh không đạt chuẩn` | Thiếu sáng, mờ hoặc có nhiều hơn 1 người trong khung | Từ chối lưu mẫu (`E105`), hướng dẫn chụp lại |
| `Chưa có đồng ý` | Thiếu cờ xác nhận `consent` khi đăng ký | Chặn lưu dữ liệu sinh trắc học |

## 6. Điểm Mở để Bạn Quyết định
- Thực tế xưởng bạn có thực sự cần bật nhận diện khuôn mặt không, hay chỉ dừng ở RFID + PIN?
- Nếu bật, yêu cầu chụp tối thiểu mấy góc mặt (chính diện hay thêm góc nghiêng nhẹ)?
- Khóa mã hóa vector sinh trắc học sẽ lưu ở biến môi trường hệ thống hay chip bảo mật rời?
