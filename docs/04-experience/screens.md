# Thiết kế Giao diện & Điểm chạm Tương tác (Interfaces & Screens)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `04-experience` |
| **Phạm vi áp dụng** | Giao diện màn hình Kiosk HMI, bảng nút bấm vật lý và tín hiệu đèn/còi |
| **Mã định danh liên quan** | `UI-SCR-001` đến `UI-SCR-008`, `HMI-PHYS-001` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Điểm chạm Vật lý & Tín hiệu Ngoại vi (`HMI-PHYS-001`)

```text
+-------------------------------------------------------------+
|                TỦ LƯU TRỮ VERTICAL CAROUSEL                 |
|                                                             |
|   [ ĐÈN THÁP 3 MÀU: ĐỎ (Lỗi) | VÀNG (Chờ) | XANH (Ready) ]  |
|                                                             |
|   +-----------------------+     +-----------------------+   |
|   |   CAMERA 1 (MẶT)      |     |  CÒI BÁO CÔNG NGHIỆP  |   |
|   +-----------------------+     +-----------------------+   |
|                                                             |
|   +-----------------------------------------------------+   |
|   |                                                     |   |
|   |         MÀN HÌNH CẢM ỨNG KIOSK HMI (15.6 INCH)      |   |
|   |                                                     |   |
|   +-----------------------------------------------------+   |
|                                                             |
|   [ NÚT START VẬT LÝ (XANH) ]    [ NÚT E-STOP KHẨN CẤP (ĐỎ) ]|
|                                                             |
|   =======================================================   |
|   |              CỬA KHOANG THAO TÁC TỰ ĐỘNG            |   |
|   |      (Trục vít me bi + Mành quang an toàn chống kẹp)|   |
|   |                                                     |   |
|   |    [ Đèn LED thanh chiếu sáng + Camera 2 bên trong] |   |
|   =======================================================   |
+-------------------------------------------------------------+
```

### Quy ước Tín hiệu Đèn tháp & Còi báo:
* **Đèn XANH sáng liên tục:** Hệ thống `SYSTEM_READY`, cửa đóng, sẵn sàng phục vụ.
* **Đèn VÀNG nhấp nháy:** Khay đang di chuyển hoặc cửa đang đóng/mở.
* **Đèn ĐỎ sáng liên tục + Còi kêu kéo dài:** Sự cố khẩn cấp (E-STOP bị nhấn, mất liên lạc PLC-Pi, kẹt cơ khí).
* **Còi Bip 3 tiếng ngắt quãng:** Quá thời gian thao tác 60s, hoặc phát hiện sai lệch kiểm đếm thị giác.

---

## 2. Đặc tả Bố cục Màn hình Cảm ứng Kiosk Web UI

### `UI-SCR-001` · Màn hình Chờ Khởi động & Nhận diện (`Screen: IDLE / AUTH`)
```text
+-------------------------------------------------------------+
| TỦ XOAY LƯU TRỮ VẬT TƯ THÔNG MINH             05/11/2026 07:00|
| Trạng thái: HỆ THỐNG SẴN SÀNG                Khay hiện tại: #01|
+-------------------------------------------------------------+
|                                                             |
|                    [ KHUNG HÌNH CAMERA 1 ]                  |
|                 (Hiển thị khi chạm BẮT ĐẦU)                 |
|                                                             |
|                     Vui lòng nhìn thẳng vào                 |
|                     Camera để nhận diện                     |
|                                                             |
|                 +-------------------------+                 |
|                 |    BẮT ĐẦU XÁC THỰC     |                 |
|                 +-------------------------+                 |
|                                                             |
+-------------------------------------------------------------+
```

---

### `UI-SCR-002` · Màn hình Menu Chính Công nhân (`Screen: WORKER_DASHBOARD`)
```text
+-------------------------------------------------------------+
| Xin chào: NGUYỄN VĂN A (Mã NV: NV-102)        [ ĐĂNG XUẤT ] |
| Bộ phận: Xưởng Cơ khí Chế tạo 1                             |
+-------------------------------------------------------------+
|                                                             |
|       +-----------------------+   +-----------------------+ |
|       |                       |   |                       | |
|       |     MƯỢN VẬT TƯ       |   |      TRẢ VẬT TƯ       | |
|       |   (Lấy công cụ mới)   |   |   (Hoàn trả dụng cụ)  | |
|       |                       |   |                       | |
|       +-----------------------+   +-----------------------+ |
|                                                             |
|       Đang mượn: 03 dụng cụ (Cờ lê 17, Tua vít bake, Kìm nhọn)|
+-------------------------------------------------------------+
```

---

### `UI-SCR-003` · Màn hình Chọn Vật tư Mượn (`Screen: BORROW_SELECTION`)
```text
+-------------------------------------------------------------+
| MƯỢN VẬT TƯ · CHỌN DANH MỤC                    [ QUAY LẠI ] |
+-------------------------------------------------------------+
| [TÌM KIẾM...]  | Danh mục: [Tua vít v] [Cờ lê v] [Kìm v]    |
+-------------------------------------------------------------+
| [Ảnh] Tua vít Bake PH2    | Khay #03 | Tồn: 05 | [-] [ 1 ] [+] |
| [Ảnh] Cờ lê vòng miệng 14 | Khay #05 | Tồn: 02 | [-] [ 1 ] [+] |
| [Ảnh] Kìm cắt chân linh kiện|Khay #03| Tồn: 04 | [-] [ 0 ] [+] |
+-------------------------------------------------------------+
| GIỎ VẬT TƯ: 02 món (Khay #03, Khay #05)                     |
|                   +-----------------------+                 |
|                   |   XÁC NHẬN GỌI KHAY   |                 |
|                   +-----------------------+                 |
+-------------------------------------------------------------+
```

---

### `UI-SCR-004` · Màn hình Thao tác Khay & Đóng/Mở Cửa (`Screen: TRAY_OPERATION`)
```text
+-------------------------------------------------------------+
| ĐANG PHỤC VỤ KHAY: #03 (1/2)                   Thời gian: 45s|
| Trạng thái: CỬA ĐÃ MỞ · VUI LÒNG LẤY DỤNG CỤ                |
+-------------------------------------------------------------+
| VẬT TƯ CẦN LẤY TẠI KHAY NÀY:                                |
|  -> 01 x Tua vít Bake PH2 (Tại Hộc định hình A2 - Nhấp nháy)|
|                                                             |
| [ SƠ ĐỒ VỊ TRÍ HỘC KHAY ]                                   |
| +--------+--------+--------+                                |
| |  A1    |* A2 *  |  A3    |  <-- Lấy tại ô A2              |
| +--------+--------+--------+                                |
|                                                             |
| Lưu ý: Lấy đúng vị trí và nhấn HOÀN TẤT trước khi rời đi    |
|                                                             |
|                 +-------------------------+                 |
|                 |   HOÀN TẤT LẤY HÀNG     |                 |
|                 +-------------------------+                 |
+-------------------------------------------------------------+
```

---

### `UI-SCR-005` · Màn hình Cảnh báo Sai lệch & Cho phép Sửa sai (`Screen: MISMATCH_RETRY`)
```text
+-------------------------------------------------------------+
| CẢNH BÁO: PHÁT HIỆN SAI LỆCH KIỂM ĐẾM!          [ LƯỢT 1/1 ] |
+-------------------------------------------------------------+
| HỆ THỐNG GHI NHẬN THAO TÁC CHƯA CHÍNH XÁC:                  |
| - Đăng ký lấy: 01 Tua vít Bake                              |
| - AI phát hiện: Bị thiếu thêm 01 Kìm cắt tại ô A3!          |
|                                                             |
| [ ẢNH TRƯỚC THAO TÁC ]         [ ẢNH THỰC TẾ HIỆN TẠI ]     |
| +--------------------+         +--------------------+       |
| |   (Đủ 2 dụng cụ)   |         | (Mất cả 2 dụng cụ!)|       |
| +--------------------+         +--------------------+       |
|                                                             |
| Hệ thống sẽ mở lại cửa. Vui lòng kiểm tra và đặt lại đúng!  |
|                 +-------------------------+                 |
|                 |     MỞ CỬA SỬA SAI      |                 |
|                 +-------------------------+                 |
+-------------------------------------------------------------+
```

---

### `UI-SCR-006` · Màn hình Dừng Phiên theo Phương án A (`Screen: INCIDENT_HOLD`)
```text
+-------------------------------------------------------------+
| PHIÊN LÀM VIỆC BỊ TẠM KHÓA · CHỜ XÁC MINH                   |
+-------------------------------------------------------------+
| Sau lượt sửa sai, số lượng vật tư trong khay vẫn không khớp!|
|                                                             |
| - Mã giao dịch: TX-20261105-0012                            |
| - Người thực hiện: NGUYỄN VĂN A (NV-102)                    |
| - Khay lưu trữ: #03                                         |
| - Trạng thái hệ thống: ĐÃ KHÓA AN TOÀN · CỬA ĐÃ ĐÓNG        |
|                                                             |
| Dữ liệu hình ảnh và nhật ký đã được gửi đến Quản đốc.       |
| Vui lòng gặp Quản đốc phân xưởng để tra soát giải tỏa tủ.   |
|                                                             |
|                 +-------------------------+                 |
|                 |       ĐÓNG PHIÊN        |                 |
|                 +-------------------------+                 |
+-------------------------------------------------------------+
```

---

### `UI-SCR-007` · Màn hình Quản trị Quản đốc (`Screen: SUPERVISOR_PORTAL`)
```text
+-------------------------------------------------------------+
| CỔNG QUẢN TRỊ PHÂN XƯỞNG · QUẢN ĐỐC           [ ĐĂNG XUẤT ] |
+-------------------------------------------------------------+
| [1] QUẢN LÝ NHÂN SỰ      | [2] ĐỐI SOÁT SAI LỆCH (01 CA CHỜ)|
+-------------------------------------------------------------+
| DANH SÁCH CA CẦN DUYỆT:                                     |
|  * TX-20261105-0012: NV-102 (Nguyễn Văn A) - Lệch Khay #03   |
|                                                             |
| Chi tiết: Đăng ký mượn 1 Tua vít, thiếu thêm 1 Kìm cắt.     |
| [Xem ảnh Pre]  [Xem ảnh Post 1]  [Xem ảnh Post 2]           |
|                                                             |
| LỰA CHỌN QUYẾT ĐỊNH:                                        |
|  [ CHẤP NHẬN MƯỢN CẢ 2 ]  [ BẮT BUỘC TRẢ LẠI ]  [ HỦY CA ] |
|                                                             |
|                 +-------------------------+                 |
|                 |    XÁC NHẬN GIẢI TỎA    |                 |
|                 +-------------------------+                 |
+-------------------------------------------------------------+
```
