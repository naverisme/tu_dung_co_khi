# Thành phần Con: Quét Mã QR Định danh & Phiếu Vật tư (`src/tang_1_phan_cung/xac_thuc_the/doc_ma_qr/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Cung cấp phương án quét mã phụ trợ cho thẻ nhân viên dự phòng, phiếu nhập hàng (`PO`) hoặc mã dụng cụ đặc thù.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_1_phan_cung/xac_thuc_the/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Chuỗi dữ liệu từ máy quét QR cầm tay/gắn tủ (HID/Serial).
- **Đầu ra:** Đối tượng dữ liệu định danh hoặc mã phiếu đã kiểm cú pháp, loại bỏ ký tự điều khiển.

## 3. Logic Cốt lõi (Sơ khai)
1. Phân biệt tiền tố mã (`EMP:`, `PO:`, `TOOL:`) để định tuyến đúng sang luồng đăng nhập hoặc nhập hàng.
2. Giới hạn độ dài chuỗi và từ chối mọi mã chứa ký tự thực thi/điều khiển lạ.
3. Chống lặp tương tự đầu đọc RFID để tránh gửi trùng lệnh.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Quét mã QR"] --> B["Lọc ký tự & kiểm tiền tố"]
    B --> C["Phân loại thẻ NV / phiếu PO"]
    C --> D["Chuyển đúng nghiệp vụ xử lý"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Mã sai chuẩn` | Quét nhầm mã vạch sản phẩm không đúng tiền tố | Từ chối nhẹ nhàng và hướng dẫn quét đúng loại mã |
| `Mã quá dài/lạ` | Nghi ngờ mã rác hoặc dữ liệu chèn lệnh | Hủy ngay tại biên nhập, không ghi log nội dung nhạy cảm |

## 6. Điểm Mở để Bạn Quyết định
- Bạn có cần dùng QR để đăng nhập dự phòng khi quên thẻ RFID hay chỉ dùng để quét mã phiếu nhập hàng?
- Định dạng nội dung mã QR nội bộ (tiền tố, chữ ký chống làm giả) sẽ do bạn quy định theo hệ thống ERP nào?
- Dùng máy quét QR rời gắn tủ hay tận dụng camera phụ đọc mã?
