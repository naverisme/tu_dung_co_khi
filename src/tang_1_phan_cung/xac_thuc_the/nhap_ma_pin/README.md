# Thành phần Con: Thu nhận & Bảo vệ Mã PIN (`src/tang_1_phan_cung/xac_thuc_the/nhap_ma_pin/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Cung cấp lớp xác thực thứ hai tại tủ sau bước quẹt thẻ để chặn trường hợp mượn thẻ hoặc nhặt được thẻ người khác.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_1_phan_cung/xac_thuc_the/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Phím số công nhân chạm trên màn hình tủ (hoặc bàn phím số công nghiệp).
- **Đầu ra:** Chuỗi PIN tạm thời chỉ tồn tại trong bộ nhớ khi chuyển sang Tầng 3 đối chiếu băm.

## 3. Logic Cốt lõi (Sơ khai)
1. Giới hạn độ dài hợp lệ, chỉ nhận ký tự số và tự ẩn ký tự khi nhập (`••••`).
2. Áp dụng thời gian chờ tự xóa ô nhập nếu người dùng bỏ dở giữa chừng.
3. Tuyệt đối cấm ghi PIN vào file log, database, URL hoặc báo cáo lỗi.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Chạm phím số 0-9"] --> B["Kiểm độ dài & ẩn ký tự"]
    B --> C["Chuyển đối chiếu Tầng 3"]
    C --> D["Xóa sạch PIN khỏi RAM"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Nhập dở / hết giờ` | Người dùng rời tủ khi chưa nhấn xác nhận | Tự xóa trắng ô nhập và quay về màn chờ |
| `PIN sai định dạng` | Chứa ký tự lạ hoặc không đủ số tối thiểu | Báo nhập lại mà không tăng sai bộ đếm phần cứng |

## 6. Điểm Mở để Bạn Quyết định
- Độ dài mã PIN bắt buộc của tủ sẽ là `4`, `6` chữ số hay cho phép linh hoạt `4–6` số?
- Có bắt buộc cấm các mã PIN quá dễ đoán (như `0000`, `1234`, trùng mã nhân viên) không?
- Bạn dùng bàn phím số cảm ứng trên màn hình hay bàn phím vật lý thép không gỉ riêng?
