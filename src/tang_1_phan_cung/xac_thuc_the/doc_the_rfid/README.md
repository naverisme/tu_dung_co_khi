# Thành phần Con: Đọc & Chuẩn hóa Thẻ RFID (`src/tang_1_phan_cung/xac_thuc_the/doc_the_rfid/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Thu nhận mã thẻ nhân viên ổn định trong môi trường xưởng ồn/bụi/dầu mỡ, làm sạch dữ liệu đầu vào trước khi chuyển lên Tầng 3 kiểm chứng.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_1_phan_cung/xac_thuc_the/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Sự kiện quẹt thẻ từ đầu đọc USB HID, Serial hoặc Wiegand kèm thời gian đọc.
- **Đầu ra:** Chuỗi UID đã chuẩn hóa (`UPPER_HEX`) trong hợp đồng `IdentityCredentials(method='RFID')`.

## 3. Logic Cốt lõi (Sơ khai)
1. Loại bỏ ký tự xuống dòng/khoảng trắng thừa, chuẩn hóa chữ hoa và kiểm tra độ dài hợp lệ.
2. Chống đọc lặp (debounce): bỏ qua cùng 1 thẻ quẹt liên tiếp trong cửa sổ thời gian ngắn.
3. Không tự tra quyền hay tự cấp phép tại lớp phần cứng.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Quẹt thẻ vật lý"] --> B["Làm sạch & chuẩn hóa UID"]
    B --> C["Chống đọc lặp debounce"]
    C --> D["Gửi sang lớp xác thực Tầng 3"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Định dạng UID lỗi` | Chuỗi rỗng, quá ngắn hoặc chứa ký tự nhiễu | Bỏ qua gói tin, báo người dùng quẹt lại thẻ |
| `Mất đầu đọc thẻ` | Cáp USB/Serial bị lỏng hoặc treo thiết bị | Báo lỗi phần cứng `E203` lên trạng thái tủ |

## 6. Điểm Mở để Bạn Quyết định
- Loại thẻ công ty đang dùng là tần số nào (`125 kHz EM4100`, `13.56 MHz Mifare`, hay thẻ khác)?
- Đầu đọc giao tiếp theo kiểu bàn phím USB HID hay cổng Serial RS-232/UART?
- Thời gian chống quẹt lặp (`debounce`) bạn muốn đặt `1.5s` hay giá trị khác?
