# Thành phần Con: Hủy Dữ liệu Sinh trắc học (`src/tang_2_logic_va_thi_giac/thi_giac_khuon_mat/huy_du_lieu_sinh_trac/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Đảm bảo tuân thủ quyền riêng tư dữ liệu cá nhân bằng cách xóa triệt để vector khuôn mặt ngay khi nhân viên nghỉ việc hoặc yêu cầu hủy.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_2_logic_va_thi_giac/thi_giac_khuon_mat/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Sự kiện `OFFBOARD_USER` từ quy trình người dùng hoặc yêu cầu rút đồng ý từ `ADMIN`.
- **Đầu ra:** Xác nhận xóa vĩnh viễn template khuôn mặt và dòng log kiểm toán không chứa vector.

## 3. Logic Cốt lõi (Sơ khai)
1. Xóa toàn bộ vector liên quan tới `user_id` trong cùng vòng đời với thao tác tắt tài khoản.
2. Không giữ bản lưu tạm hay cache RAM của khuôn mặt đã bị hủy.
3. Ghi vết thời điểm, người yêu cầu và lý do xóa vào nhật ký kiểm toán.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Sự kiện nghỉ việc / rút đồng ý"] --> B["Xóa vector trong DB & cache"]
    B --> C["Xác nhận 0 bản ghi còn lại"]
    C --> D["Ghi audit_logs"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Lỗi xóa dở dang` | Không xóa được do khóa DB hoặc lỗi truy cập | Cảnh báo đỏ cho `ADMIN` và chặn đóng hoàn tất quy trình hủy |
| `Thiếu quyền hủy` | Người dùng không đủ quyền `ADMIN` gửi yêu cầu xóa của người khác | Từ chối `403`, giữ nguyên dữ liệu |

## 6. Điểm Mở để Bạn Quyết định
- Trong bản sao lưu DB định kỳ, bạn chấp nhận giữ dữ liệu sinh trắc mã hóa tới khi vòng xoay backup hết hạn hay cần xóa riêng?
- Khi mô hình AI nâng cấp phiên bản (`model_version` mới), bạn tự động xóa mẫu cũ để đăng ký lại hay giữ song song?
- Có cần in/xuất biên bản xác nhận đã xóa dữ liệu sinh trắc cho phòng nhân sự không?
