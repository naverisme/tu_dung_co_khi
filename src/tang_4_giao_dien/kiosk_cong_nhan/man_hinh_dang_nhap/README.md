# Thành phần Con: Màn hình Đăng nhập Kiosk (`SCR-OP-01`) (`src/tang_4_giao_dien/kiosk_cong_nhan/man_hinh_dang_nhap/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Điểm bắt đầu đơn giản, rõ ràng nhất cho công nhân khi đứng trước tủ (hỗ trợ găng tay, không gây rối mắt bằng menu kỹ thuật).
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_4_giao_dien/kiosk_cong_nhan/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Sự kiện quẹt thẻ RFID, thao tác chạm phím số PIN và trạng thái sẵn sàng của tủ.
- **Đầu ra:** Yêu cầu xác thực gửi xuống Tầng 3 hoặc biểu ngữ cảnh báo khóa đăng nhập khi tủ có sự cố.

## 3. Logic Cốt lõi (Sơ khai)
1. Chỉ hiển thị hướng dẫn quẹt thẻ, trạng thái tủ sẵn sàng/bận và bàn phím số cỡ lớn.
2. Tự động chặn nút đăng nhập nếu hệ thống báo dừng khẩn cấp, mất PLC hoặc đầy đĩa.
3. Chống chạm đúp và tự làm trắng ô PIN nếu quá thời gian chờ.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Chờ quẹt thẻ"] --> B["Hiện bàn phím PIN cảm ứng"]
    B --> C["Gửi xác thực Tầng 3"]
    C --> D["Vào chọn đồ hoặc báo lỗi E301"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Sai PIN / khóa tạm` | Nhận mã `E301` từ backend | Hiện thông báo rõ ràng kèm thời gian còn lại phải chờ |
| `Tủ đang bận / lỗi cứng` | Nhận `E401`, `E201`, `E205` hoặc `E501` | Phủ banner trạng thái và khóa thao tác mở phiên |

## 6. Điểm Mở để Bạn Quyết định
- Kích thước màn hình cảm ứng gắn tủ dự kiến (`7 inch`, `10 inch`, hay `15 inch`) và độ phân giải mục tiêu?
- Bạn muốn giao diện Kiosk chạy bằng trình duyệt Kiosk offline hay ứng dụng Qt6 gốc?
- Có hiển thị thêm logo công ty, tên tủ và số điện thoại hỗ trợ nội bộ ngay trên màn chờ không?
