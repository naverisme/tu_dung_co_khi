# Thành phần Con: Bảng Mã lỗi Hệ thống (`src/dung_chung/ma_loi_he_thong/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Chuẩn hóa một từ điển mã lỗi duy nhất (`E1xx–E5xx`) để PLC, thị giác, quy trình, CSDL, nhật ký kiểm toán và giao diện hiển thị nói cùng một ngôn ngữ.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `dung_chung/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Sự cố phát sinh từ phần cứng, thuật toán, xác thực, máy trạng thái hoặc lưu trữ.
- **Đầu ra:** Mã lỗi chuẩn (`../error_codes.py`), nhóm phân hệ, mức nghiêm trọng và gợi ý hành động an toàn.

## 3. Logic Cốt lõi (Sơ khai)
1. Mỗi dải mã thuộc duy nhất 1 nhóm: `E1xx` thị giác, `E2xx` PLC/phần cứng, `E3xx` bảo mật, `E4xx` quy trình, `E5xx` lưu trữ.
2. Tách rõ mã lỗi cho phép tự sửa (`HAZARD`/`FOD`) với mã lỗi khóa cứng chờ quản đốc/kỹ sư.
3. Mọi thay đổi mã lỗi phải đồng bộ giữa code và bảng mã lỗi trong tài liệu.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Sự cố phát sinh"] --> B["Ánh xạ sang mã E1xx-E5xx"]
    B --> C["Gắn mức nghiêm trọng"]
    C --> D["Gửi HMI + PLC + Audit Log"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Trùng mã lỗi` | Hai tình huống khác nhau dùng chung một mã chưa phân biệt rõ | Rà soát và tách mã con trước khi đưa vào vận hành |
| `Mã chưa đăng ký` | Tầng con trả chuỗi lỗi tự do ngoài bảng chuẩn | Quy về mã an toàn mặc định (`E105` / `E205`) và ghi log cảnh báo |

## 6. Điểm Mở để Bạn Quyết định
- Bạn muốn giữ mã ngắn gọn `E103`–`E503` hay mở rộng thêm mã con 4 chữ số cho từng loại cảm biến?
- Có cần thêm thông điệp tiếng Anh song song với tiếng Việt trên log kỹ thuật không?
- Mức phân loại nào sẽ tự động kích hoạt còi/đèn đỏ thay vì chỉ ghi cảnh báo?
