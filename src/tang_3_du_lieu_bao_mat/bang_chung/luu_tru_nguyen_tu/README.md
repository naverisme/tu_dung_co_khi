# Thành phần Con: Lưu trữ Ảnh Nguyên tử & Xác minh (`src/tang_3_du_lieu_bao_mat/bang_chung/luu_tru_nguyen_tu/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Lưu ảnh bằng chứng (`BEFORE`, `AFTER`, `OVERLAY`, `SETUP`) ra ngoài SQLite theo cách an toàn trước mất điện và chống giả mạo file.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_3_du_lieu_bao_mat/bang_chung/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Mảng ảnh hoặc bytes JPEG/PNG, thông tin khay/phiên và loại ảnh.
- **Đầu ra:** Tệp ảnh trên đĩa (`YYYY/MM/DD/<tray>/<id>.jpg`) kèm bản ghi metadata và `sha256` trong DB.

## 3. Logic Cốt lõi (Sơ khai)
1. Ghi ra file tạm `.tmp`, gọi `fsync`, rồi đổi tên nguyên tử sang file đích để không bao giờ sót ảnh cụt.
2. Chia thư mục theo ngày/tháng/năm nhằm giữ tốc độ truy cập ổn định trên thẻ nhớ Linux.
3. Chặn đường dẫn thoát ra ngoài thư mục gốc (`path traversal`) và kiểm lại `sha256` mỗi khi đọc ảnh.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Ảnh + metadata"] --> B["Ghi file .tmp + fsync"]
    B --> C["Đổi tên nguyên tử .jpg"]
    C --> D["Ghi SHA-256 vào DB"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Sai checksum / mất file` | Ảnh bị sửa lén hoặc hỏng thẻ nhớ (`E502`) | Từ chối hiển thị ảnh, ghi cảnh báo đỏ vào nhật ký kiểm toán |
| `Đường dẫn không hợp lệ` | Đầu vào chứa `..` hoặc symlink ra ngoài kho ảnh | Chặn ngay trước khi chạm hệ thống tệp |

## 6. Điểm Mở để Bạn Quyết định
- Chất lượng nén JPEG cho ảnh bằng chứng giao dịch thường (`85`) và ảnh sự cố (`95` hay PNG) bạn chọn mức nào?
- Có muốn giữ nguyên ảnh gốc chưa vẽ đè bên cạnh ảnh `OVERLAY` cho mọi giao dịch lỗi không?
- Có cần mã hóa ảnh bằng chứng trên đĩa không hay chỉ bảo vệ quyền đọc Linux cục bộ?
