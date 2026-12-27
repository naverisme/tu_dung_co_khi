# Thành phần Con: Kiểm định Chất lượng Ảnh & Mã băm (`src/tang_1_phan_cung/camera/kiem_dinh_chat_luong_anh/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Chặn sớm ảnh mờ, cháy sáng, quá tối hoặc thiếu vùng quan sát trước khi đưa vào thuật toán kiểm đếm, đồng thời gắn mã băm truy vết ngay lúc chụp.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_1_phan_cung/camera/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Khung hình BGR đã lọc nhiễu và các ngưỡng chất lượng cấu hình sẵn.
- **Đầu ra:** Bản ghi ảnh kèm cờ `quality_ok`, chỉ số `sharpness_var`, `mean_luma`, thời gian UTC và mã `sha256`.

## 3. Logic Cốt lõi (Sơ khai)
1. Tính phương sai Laplacian để đo độ nét và giá trị sáng trung bình để bắt sự cố hỏng LED hoặc che ống kính.
2. Tính mã băm `SHA-256` ngay trên dữ liệu ảnh đầu ra để bảo toàn chuỗi bằng chứng.
3. Nếu không đạt chất lượng → đánh dấu yêu cầu `Retry-Once` ở quy trình thay vì cố suy luận trên ảnh xấu.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Ảnh sạch sau lọc"] --> B["Đo độ nét & độ sáng"]
    B --> C["Tính SHA-256 + timestamp"]
    C --> D["Trả PASS hoặc yêu cầu chụp lại"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Ảnh mờ / rung` | Chỉ số độ nét thấp hơn ngưỡng cho phép | Yêu cầu chụp lại đúng 1 lần; vẫn lỗi thì khóa `E105` |
| `Quá tối / cháy sáng` | Đèn LED hỏng hoặc ánh sáng ngoài lọt mạnh vào buồng | Không cho qua kiểm định tự động, cảnh báo bảo trì LED |

## 6. Điểm Mở để Bạn Quyết định
- Ngưỡng độ nét tối thiểu (`sharpness_var`) và dải sáng hợp lệ sẽ hiệu chỉnh trên buồng chụp nào?
- Bạn muốn kiểm độ nét trên toàn ảnh hay chỉ trong vùng khung khay nằm giữa 4 AprilTag?
- Mã băm `SHA-256` nên tính trên mảng pixel thô hay trên chính file JPEG sẽ lưu đĩa?
