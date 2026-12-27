# Thành phần Con: Giao diện Nhập hàng & Kiểm kê Quản đốc (`src/tang_4_giao_dien/giam_sat_quan_doc/nhap_hang_va_kiem_ke/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Màn hình thao tác trực tiếp tại tủ giúp Quản đốc nhập bổ sung vật tư, xuất hủy đồ hỏng và kiểm kê chu kỳ theo quy trình `W4`.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_4_giao_dien/giam_sat_quan_doc/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Tài khoản `SUPERVISOR`/`ADMIN` truy cập tại `127.0.0.1`, mã chứng từ, loại nghiệp vụ và số lượng khai báo.
- **Đầu ra:** Phiên `W4` gửi xuống backend và biên nhận kết quả đối soát ảnh/cân ngay sau khi đóng cửa.

## 3. Logic Cốt lõi (Sơ khai)
1. Ẩn/khóa nút mở tủ khi Quản đốc truy cập từ máy tính mạng LAN (vẫn enforced ở backend bằng `E303`).
2. Hướng dẫn rõ từng bước: quét/nhập mã phiếu → chọn hốc → mở cửa thao tác → đóng cửa chờ đối soát.
3. Nếu kiểm kê phát hiện lệch: hiện rõ danh sách hốc lệch và chuyển thẳng đường dẫn sang hàng đợi giải tỏa.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Chọn Nhập / Hủy / Kiểm kê"] --> B["Nhập mã phiếu + Re-Auth tại tủ"]
    B --> C["Mở cửa thao tác & đóng lại"]
    C --> D["Hiện kết quả khớp / lệch W3"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Gọi từ ngoài tủ` | Truy cập từ IP LAN khác `127.0.0.1` (`E303`) | Khóa thao tác và nhắc thực hiện trực tiếp tại màn hình tủ |
| `Sai lệch đối soát` | Camera hoặc cân phát hiện không khớp khai báo | Không cập nhật số lượng, hiện ngay lý do và phiếu sự cố |

## 6. Điểm Mở để Bạn Quyết định
- Có cho phép Quản đốc nạp nhiều hốc trong cùng 1 khay chỉ với 1 lần mở cửa không?
- Bạn muốn nhập mã chứng từ bằng bàn phím ảo hay ưu tiên quét mã vạch/QR trên phiếu giao hàng?
- Có cần thêm mục lịch sử các đợt nhập/kiểm kê gần nhất ngay trên cùng màn hình không?
