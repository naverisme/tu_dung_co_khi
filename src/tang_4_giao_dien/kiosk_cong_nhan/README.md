# Giao diện Kiosk Công nhân (`kiosk_cong_nhan/`)

**Đối tượng:** `OPERATOR` — thao tác mượn/trả dụng cụ hàng ngày ngay tại màn hình cảm ứng gắn trên tủ.

- **Kênh mạng:** **chỉ Local (`127.0.0.1` / Native Qt6 HMI)** — cấm gọi lệnh mở cửa hoặc xoay khay từ mạng LAN.
- **Luồng 4 màn hình tuyến tính:** `Quẹt thẻ RFID + PIN` → `Chọn đồ cần mượn / trả` → `Mở & đóng cửa (đếm ngược 120s)` → `Kết quả xanh PASS / vòng đỏ hốc lỗi`.
- **Bảo mật & tiện dụng:** nút bấm tối thiểu `56–64 px`, bàn phím số ảo, không có menu cấu hình, tự đăng xuất sau `30–45s` hoặc sau khi đóng cửa xong `3s`.
- **Trạng thái hiện tại:** khung chờ triển khai (Giai đoạn 4 trong [LO_TRINH.md](../../../docs/LO_TRINH.md)).
