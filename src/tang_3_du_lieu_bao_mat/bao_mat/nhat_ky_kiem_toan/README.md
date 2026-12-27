# Thành phần Con: Nhật ký Kiểm toán Chuỗi băm (`src/tang_3_du_lieu_bao_mat/bao_mat/nhat_ky_kiem_toan/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Ghi lại toàn bộ hành động trọng yếu (đăng nhập, mở tủ, giải tỏa, sửa quyền, xuất báo cáo) theo dạng chuỗi băm để phát hiện ngay nếu bị chỉnh sửa lén.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_3_du_lieu_bao_mat/bao_mat/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Người thực hiện, vai trò, kênh, IP, hành động, đối tượng và bản chụp `before`/`after` đã che bí mật.
- **Đầu ra:** Dòng mới bất biến trong `audit_logs` nối `prev_hash → row_hash` và kết quả kiểm tra chuỗi.

## 3. Logic Cốt lõi (Sơ khai)
1. Tự động che các trường bí mật (`pin_hash`, `password_hash`, `totp_secret`) trước khi ghi JSON vào nhật ký.
2. Tính băm liên hoàn nối đuôi nhau từ dòng `GENESIS` để 1 thay đổi nhỏ cũng làm gãy chuỗi.
3. Cung cấp hàm kiểm tra toàn vẹn chuỗi định kỳ để cảnh báo ngay khi có dấu hiệu can thiệp file DB.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Sự kiện trọng yếu"] --> B["Che trường bí mật"]
    B --> C["Nối prev_hash -> row_hash"]
    C --> D["Ghi bất biến & kiểm chuỗi"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Gãy chuỗi băm` | Dòng nhật ký bị sửa/xóa trực tiếp ngoài ứng dụng | Báo lỗi nghiêm trọng `E502`, khóa thao tác nhạy cảm chờ kiểm tra |
| `Lộ bí mật trong log` | Gọi ghi log vô tình truyền chuỗi PIN/token thô | Lớp lọc `redact` tự động thay thế trước khi ghi xuống đĩa |

## 6. Điểm Mở để Bạn Quyết định
- Có cần ký số/đẩy bản tóm tắt `row_hash` cuối ngày sang máy chủ ngoài để chống thay cả file DB không?
- Bạn muốn lưu nhật ký kiểm toán bao lâu trước khi kết xuất lưu trữ lạnh (1 năm, 3 năm, hay vĩnh viễn)?
- Tần suất chạy kiểm tra tự động toàn bộ chuỗi băm (`verify_chain`) sẽ là khi khởi động hay mỗi đêm?
