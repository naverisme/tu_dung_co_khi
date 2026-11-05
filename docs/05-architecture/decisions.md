# Quyết định Kỹ thuật then chốt (Architecture Decision Records - ADR)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Đã phê duyệt (Approved) |
| **Trụ cột DCA** | `05-architecture` |
| **Phạm vi áp dụng** | Toàn hệ thống Tủ Vertical Carousel |
| **Mã định danh liên quan** | `ADR-001` đến `ADR-005` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. `ADR-001` · Lựa chọn Phương án A cho cơ chế xử lý ngoại lệ sai lệch kiểm đếm

* **Bối cảnh:** Khi công nhân thao tác lấy hoặc trả vật tư, phân hệ AI có thể phát hiện sai lệch số lượng so với danh mục đăng ký. Nếu hệ thống tự động đưa tủ về Home hoặc tự ý chuyển sang khay tiếp theo, dữ liệu tồn kho sẽ bị sai lệch vĩnh viễn và không còn bằng chứng hiện trường để truy cứu trách nhiệm.
* **Quyết định kỹ thuật:**
  1. Cho phép công nhân sửa sai đúng 01 lượt (mở lại cửa khay hiện tại để điều chỉnh).
  2. Nếu sau lượt sửa mà kết quả AI vẫn là `SAI LỆCH (MISMATCH)`: **DỪNG PHIÊN NGAY LẬP TỨC**.
  3. Cửa khoang đóng an toàn; **KHÔNG tự động chuyển khay tiếp theo, KHÔNG tự động quay về Home**.
  4. Ghi nhận giao dịch ở trạng thái `CHỜ XÁC MINH (PENDING_VERIFICATION)`, lưu đầy đủ chuỗi ảnh bằng chứng (`IMG_PRE`, `IMG_POST_1`, `IMG_POST_2`).
  5. Chỉ Quản đốc mới có thẩm quyền đối soát và giải tỏa trạng thái khóa tủ.
* **Hệ quả & Đánh đổi:** Tăng thời gian chờ nếu có sự cố xảy ra, nhưng bảo toàn 100% tính toàn vẹn dữ liệu tồn kho và ngăn chặn triệt để hành vi gian lận hoặc bỏ quên công cụ (FOD).

---

## 2. `ADR-002` · Phân tách ranh giới an toàn giữa PLC và Raspberry Pi

* **Bối cảnh:** Một số ý kiến ban đầu đề xuất nối thẳng nút E-STOP và cảm biến an toàn vào GPIO của Raspberry Pi để phần mềm xử lý.
* **Quyết định kỹ thuật:**
  1. **Tuyệt đối cấm** việc phụ thuộc vào hệ điều hành Linux/Raspberry Pi để thực hiện các chức năng an toàn tính mạng.
  2. PLC Panasonic là cơ quan duy nhất chịu trách nhiệm giám sát an toàn thời gian thực (Hard Real-time): nút E-STOP, rơ le an toàn, mành quang và phanh từ servo đều đấu nối trực tiếp vào mạch cứng của tủ điện và module I/O của PLC.
  3. Raspberry Pi chỉ gửi yêu cầu mức cao (`High-level Intent`) và nhận phản hồi trạng thái qua mạng Ethernet Modbus TCP.
* **Hệ quả & Đánh đổi:** Tốn thêm chi phí và công đấu nối rơ le/PLC, nhưng đảm bảo hệ thống đạt độ tin cậy an toàn công nghiệp, không bị treo máy hay trễ thời gian do tải CPU của hệ điều hành nhúng.

---

## 3. `ADR-003` · Khóa liên động chuyển động servo với tiếp điểm hành trình cửa

* **Bối cảnh:** Khung khay cơ khí bên trong tủ xoay di chuyển qua cửa với khoảng hở rất hẹp (~13 cm). Nếu servo quay khi cửa đang mở hoặc công nhân đang thò tay vào sẽ gây tai nạn nghiêm trọng và phá hủy cơ khí.
* **Quyết định kỹ thuật:**
  1. Thiết kế khóa liên động 2 tầng (Hardware & Software):
     - *Phần cứng:* Tiếp điểm thường mở (NO) của công tắc hành trình "ĐÓNG HẾT" được đấu nối tiếp vào mạch nguồn kích hoạt chân Servo-ON (`SRV-ON`) của driver A5.
     - *Phần mềm:* Trong chương trình thang (Ladder) của PLC, lệnh phát xung chỉ được thực thi khi cờ `DI_DOOR_FULLY_CLOSED = 1`.
  2. Khi cửa mở, ngắt tuyệt đối xung phát ra cho động cơ servo.
* **Hệ quả & Đánh đổi:** Loại trừ hoàn toàn rủi ro tủ quay kẹp tay công nhân kể cả khi phần mềm máy tính nhúng bị lỗi gửi sai lệnh.

---

## 4. `ADR-004` · Áp dụng Idempotent Command Nonce trong truyền thông Modbus TCP

* **Bối cảnh:** Mạng Ethernet công nghiệp có thể gặp độ trễ ngẫu nhiên. Nếu Pi gửi lệnh `MoveTray(3)` nhưng bị timeout ở tầng ứng dụng và gửi lại lần 2, PLC có thể hiểu là 2 lệnh quay khay riêng biệt dẫn đến quay sai vị trí.
* **Quyết định kỹ thuật:**
  1. Mỗi gói tin ghi lệnh từ Pi xuống thanh ghi Holding Register của PLC phải đi kèm một mã `REG_COMMAND_NONCE` (Transaction Nonce) tăng dần.
  2. PLC lưu trữ mã `LAST_NONCE_PROCESSED`. Khi nhận được lệnh ghi mới, PLC chỉ kích hoạt máy trạng thái nếu `REG_COMMAND_NONCE > LAST_NONCE_PROCESSED`.
* **Hệ quả & Đánh đổi:** Yêu cầu thêm logic quản lý nonce trên cả PLC và Pi, nhưng triệt tiêu 100% rủi ro thực thi lệnh trùng lặp.

---

## 5. `ADR-005` · Áp dụng Soft Delete cho tài khoản người dùng và Lưu trữ Snapshot ảnh

* **Bối cảnh:** Khi nhân sự nghỉ việc hoặc bị thu hồi quyền, nếu thực hiện lệnh xóa bản ghi trong CSDL sẽ gây gãy khóa ngoại của các giao dịch mượn/trả trong quá khứ hoặc mất dấu vết trách nhiệm.
* **Quyết định kỹ thuật:**
  1. Sử dụng cờ `is_active = FALSE` để vô hiệu hóa tài khoản, không bao giờ dùng lệnh `DELETE`.
  2. Mọi giao dịch kiểm đếm thị giác đều lưu ảnh vật lý dạng file tĩnh `.jpg` trong thư mục lưu trữ kèm đường dẫn băm trong CSDL.
* **Hệ quả & Đánh đổi:** Dung lượng CSDL và thẻ nhớ tăng theo thời gian (cần thiết lập chính sách sao lưu backup định kỳ), nhưng đảm bảo khả năng truy xuất bằng chứng phục vụ kiểm toán nhà máy 100%.
