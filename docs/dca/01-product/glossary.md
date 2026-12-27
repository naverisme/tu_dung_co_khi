# Bảng Thuật ngữ Chuẩn (Glossary)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `01-product` |
| **Phạm vi áp dụng** | Toàn bộ các tài liệu thuộc hệ thống Tủ lưu trữ Vertical Carousel |
| **Mã định danh liên quan** | `GLOS-001` đến `GLOS-016` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Mục đích tài liệu

Tài liệu này định nghĩa chính xác và thống nhất toàn bộ các thuật ngữ chuyên ngành Cơ điện tử, Tự động hóa PLC, Thị giác máy tính và Quy trình quản lý kho được sử dụng xuyên suốt bộ tài liệu 8 trụ cột, tránh nhầm lẫn giữa các kỹ sư phần mềm, cơ khí và điều khiển.

---

## 2. Bảng thuật ngữ kỹ thuật chuyên ngành

| Thuật ngữ | Mã viết tắt | Định nghĩa kỹ thuật chuẩn | Phân biệt & Cảnh báo |
|---|:---:|---|---|
| **Vertical Carousel** | VC | Cơ cấu tủ xoay đứng nhiều tầng khay, di chuyển theo vòng lặp thẳng đứng kín thông qua hệ thống xích tải dẫn động bởi động cơ servo. | Không nhầm với hệ thống thang nâng đứng (Vertical Lift Module - VLM có bàn nâng độc lập). |
| **Servo MINAS A5** | A5 | Dòng động cơ và driver servo kỹ thuật số của hãng Panasonic, hỗ trợ chế độ điều khiển vị trí phát xung/hướng và bus truyền thông. | Phải phân biệt rõ tín hiệu điều khiển từ PLC và tín hiệu phản hồi từ Driver. |
| **In-Position** | `INP` | Tín hiệu ngõ ra của driver servo thông báo vị trí rotor hiện tại đã nằm trong dải sai số cho phép cài đặt tại tham số `Pr4.31`. | **Cảnh báo:** `INP` chỉ chứng minh trục motor đã dừng, KHÔNG chứng minh khay cơ khí đã tới vị trí do độ võng xích. |
| **Holding Brake** | `BRK` | Phanh ma sát điện từ tích hợp bên trong servo, dùng để giữ cứng trục motor khi đã dừng hoàn toàn hoặc khi mất điện. | Không được dùng phanh này để hãm dừng khẩn cấp rotor đang quay tốc độ cao (sẽ gây cháy bố phanh). |
| **Dynamic Brake** | `DB` | Mạch hãm động năng tiêu tán năng lượng điện cảm ứng của cuộn dây động cơ qua điện trở hãm, giúp dừng nhanh motor khi ngắt nguồn. | Hoạt động phối hợp với Holding Brake để chống rơi tự do khi mất nguồn đột ngột. |
| **Safety Interlock** | `SIL` | Khóa liên động an toàn phần cứng và phần mềm, ngăn chặn chuyển động nguy hiểm khi điều kiện an toàn chưa thỏa mãn. | Cấm tuyệt đối servo quay khi cửa chưa đóng hoàn toàn (tiếp điểm hành trình cửa hở mạch). |
| **Poka-Yoke** | `PY` | Nguyên lý chống nhầm lẫn trong kỹ thuật công nghiệp Nhật Bản, thiết kế hệ thống sao cho thao tác sai không thể xảy ra hoặc bị phát hiện ngay lập tức. | Ứng dụng trong việc kiểm đếm thị giác 2 lớp và cảnh báo sai lệch tức thì. |
| **Camera 1** | `CAM-01` | Camera góc rộng đặt tại mặt trước tủ, chịu trách nhiệm nhận diện và xác thực sinh trắc học khuôn mặt người vận hành. | Chỉ hoạt động khi có yêu cầu bắt đầu phiên; không bật thu hình liên tục để bảo vệ cảm biến và tính riêng tư. |
| **Camera 2** | `CAM-02` | Camera công nghiệp đặt phía trên buồng thao tác, chịu trách nhiệm chụp ảnh lòng khay phục vụ kiểm đếm vật tư Poka-Yoke. | Phối hợp với hệ thống đèn LED chiếu sáng đồng bộ để loại bỏ lóa và bóng đổ. |
| **Phương án A** | `OPT-A` | Cơ chế xử lý ngoại lệ sai lệch vật tư đã được thống nhất: cho phép sửa sai 1 lần; nếu vẫn sai thì dừng phiên, lưu trạng thái `CHỜ XÁC MINH`, khóa khay, chờ quản đốc. | Tránh việc hệ thống tự động quay về Home hoặc tự ý chuyển khay tiếp theo khi dữ liệu chưa toàn vẹn. |
| **Chờ xác minh** | `PENDING_VERIF` | Trạng thái giao dịch bị tạm ngưng khi có sai lệch chưa giải quyết được; không ghi nhận vào tồn kho chính thức cho đến khi Quản đốc đối soát. | Ngăn ngừa việc ghi khống số lượng dụng cụ vào cơ sở dữ liệu. |
| **System Ready** | `SYS_RDY` | Trạng thái hệ thống đã vượt qua chu trình tự kiểm tra khởi động: Mạch E-STOP đóng, servo ready, cửa đóng, cảm biến an toàn thông suốt, Home đã được xác lập. | Thiếu bất kỳ tín hiệu nào, hệ thống từ chối chuyển sang chế độ tự động. |
| **Idempotent Command** | `IDEM_CMD` | Lệnh gửi từ máy tính nhúng xuống PLC có chứa mã nhận diện giao dịch duy nhất (`Nonce`/`Transaction_ID`), đảm bảo việc gửi lặp lệnh không gây thực thi lặp. | Tránh lỗi gửi lại lệnh gọi khay do timeout mạng khiến carousel quay hai lần. |
| **Khớp (Match)** | `RES_MATCH` | Kết quả kiểm đếm thị giác xác nhận số lượng và phân loại vật tư trong khay khớp 100% với danh mục đăng ký mượn/trả. | Cho phép hoàn tất giao dịch khay. |
| **Sai lệch (Mismatch)** | `RES_MISMATCH` | Kết quả kiểm đếm thị giác phát hiện có sự thiếu hụt, thừa thãi hoặc nhầm lẫn loại vật tư trong khay so với đăng ký. | Kích hoạt luồng cảnh báo và mở cửa cho sửa sai lần 1. |
| **Không xác định (Undetermined)** | `RES_UNDET` | Trạng thái ảnh thu nhận không đủ chất lượng (cháy sáng, tối mờ, vật cản che khuất) để đưa ra kết luận logic. | Kích hoạt luồng chụp lại và xử lý quang học, không được quy kết là người dùng gian lận. |
