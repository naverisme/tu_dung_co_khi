# Báo cáo Phân tích Khoảng trống Kỹ thuật (Gap Analysis Report)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `07-traceability` |
| **Phạm vi áp dụng** | Đánh giá độ phủ yêu cầu, phát hiện điểm đứt gãy logic và theo dõi 6 vấn đề mở |
| **Mã định danh liên quan** | `GAP-REP-001` |
| **Người chịu trách nhiệm** | Hiền (Chủ trì Đo kiểm) & Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Mục đích tài liệu

Báo cáo này phân tích tính khép kín của toàn bộ hệ thống tài liệu kỹ thuật, rà soát 3 loại lỗi kiến trúc kinh điển (Yêu cầu mồ côi, Yêu cầu mù kiểm thử, Thiết kế thừa) và cập nhật tiến độ giải quyết 6 vấn đề kỹ thuật thực nghiệm chưa được chốt (C-01 đến C-06).

---

## 2. Kết quả Rà soát Độ phủ Kỹ thuật

```mermaid
pie title Tình trạng Độ phủ Yêu cầu (15 Yêu cầu SRS)
    "Đạt chuẩn thiết kế & Có bài test" : 15
    "Yêu cầu mồ côi (Chưa có Module)" : 0
    "Yêu cầu mù kiểm thử (Chưa có Test Case)" : 0
```

1. **Yêu cầu mồ côi (Orphan Requirements):** **0** (Không có). Toàn bộ 10 yêu cầu chức năng (`REQ-FR-001` đến `010`) và 5 yêu cầu phi chức năng (`REQ-NFR-001` đến `005`) đều đã được phân bổ cho các module xử lý cụ thể trong `05-architecture/modules.md`.
2. **Yêu cầu mù kiểm thử (Blind Requirements):** **0** (Không có). Mọi yêu cầu đều có ít nhất một ca thử nghiệm thu độc lập được đặc tả tại `06-verification/acceptance-tests.md` với tiêu chí đo lường cụ thể.
3. **Thiết kế thừa / Không rõ nguồn gốc (Extraneous Design):** **Đã loại bỏ**.
   - *Đã loại bỏ ý tưởng tự động đóng cửa sau 60s:* Vì vi phạm nghiêm trọng an toàn lao động (nguy cơ kẹp tay khi công nhân đang thao tác).
   - *Đã loại bỏ giả định tín hiệu `INP` chứng minh khay đã tới vị trí:* Bổ sung bắt buộc cảm biến tiệm cận quang định vị khay cơ khí tại mép cửa.
   - *Đã loại bỏ giả định phanh A5 tự hãm an toàn không cần tính toán:* Yêu cầu kiểm tra trình tự điều khiển `BRK-OFF` phối hợp `Servo-ON` và đề xuất trang bị UPS công nghiệp.

---

## 3. Trạng thái Đánh giá 6 Điểm Kỹ thuật Chưa chốt (C-01 đến C-06)

Bảng này theo dõi chặt chẽ tiến độ thu thập bằng chứng thực nghiệm của 6 vấn đề mở được ghi nhận trong `docs-clarifications.md`:

| Mã | Nội dung kỹ thuật cần xác minh | Trạng thái hiện tại | Bằng chứng cần thu thập trước khi vận hành máy | Phụ trách |
|:---:|---|:---:|---|:---:|
| **C-01** (`Q-001`) | **Góc nhìn Camera 2 & Khoảng hở khay ~13 cm** | Đang thực nghiệm | Ảnh chụp thực tế khay có chứa cờ lê, tua vít trong buồng máy dưới ánh sáng đèn LED tán xạ khi cửa đóng/mở; kiểm tra hiện tượng lóa kim loại chrome vanadium. | Vũ, Hải |
| **C-02** (`Q-002`) | **Xác nhận đúng mã khay & Vị trí dừng tuyệt đối** | Đang thực nghiệm | Lắp đặt cảm biến tiệm cận quang định vị khay tại mép cửa + dán mã ArUco Tag trên thành khay để Camera 2 quét xác nhận ID khay vật lý. | Tùng, Vũ |
| **C-03** (`Q-003`) | **Phanh giữ tải Servo A5, Mất nguồn & UPS** | Chờ tính toán | Tính toán mô-men kéo lệch tâm tối đa của tải $15\text{ kg}$; cấu hình thời gian nhả phanh `BRK-OFF` trễ 100ms sau `Servo-ON`; kiểm tra mạch Dynamic Brake. | Tùng |
| **C-04** (`Q-004`) | **Bảo vệ chống kẹp cửa & Phát hiện vật nhô mép khay** | Đang hoàn thiện | Đấu nối mành quang an toàn tại cửa vít me; lắp cảm biến quang thu-phát đối xứng (Thru-beam) quét biên dạng khay trước khi cho phép carousel quay. | Tùng |
| **C-05** (`Q-005`) | **Giao thức Modbus TCP & Idempotency** | Đã chốt kiến trúc | Hiện thực hóa mã `REG_COMMAND_NONCE` trên cả chương trình Ladder của PLC và driver Python trên Raspberry Pi; chạy test case `TC-COMM-001`. | Vũ, Tùng |
| **C-06** (`Q-006`) | **Điều kiện System Ready & Quy trình Homing 2 pha** | Đã chốt nguyên lý | Lập trình FSM trên PLC: chỉ cho phép tìm Home ở tốc độ JOG chậm ($\le 10\text{ rpm}$) khi cửa đã đóng 100% và mạch an toàn thông suốt. | Tùng |
