# Tiêu chí Hoàn thành Nghiệm thu (Definition of Done - DoD)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `06-verification` |
| **Phạm vi áp dụng** | Bộ tiêu chí định lượng bắt buộc trước khi bàn giao từng gói việc và toàn hệ thống |
| **Mã định danh liên quan** | `DOD-001` đến `DOD-005` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Tiêu chí Hoàn thành theo từng Chuyên môn (Subsystem DoD)

### 1.1. Gói Cơ khí, Servo & Tủ điện (`DOD-001`) — Phụ trách: Tùng
* [ ] Thiết kế cơ khí khung tủ xoay, bộ căng xích tải và cơ cấu cửa vít me bi được lắp ráp hoàn chỉnh, không bị kẹt cơ khí.
* [ ] Đã chạy thử nghiệm servo Panasonic A5 với hộp giảm tốc 1:20: độ lệch dừng cơ học $\le \pm 2\text{ mm}$ tại mọi tầng khay.
* [ ] Phanh từ tích hợp và mạch Dynamic Brake vượt qua bài thử nghiệm mất điện đột ngột với tải trọng lệch tâm $15\text{ kg}$: độ trôi $\le 10\text{ mm}$ (`TC-SAF-003`).
* [ ] Khóa liên động tiếp điểm cơ khí hành trình cửa được đấu nối đúng sơ đồ: cửa hở thì chân Servo-ON bị ngắt nguồn tuyệt đối.
* [ ] Đã kiểm tra chức năng nút dừng khẩn cấp E-STOP vật lý: ngắt nguồn động lực trong $\le 20\text{ ms}$.

### 1.2. Gói Thị giác Kiểm đếm Lòng khay & CSDL (`DOD-002`) — Phụ trách: Vũ
* [ ] Vị trí lắp đặt và góc nhìn của Camera 2 đã được thực nghiệm với khoảng hở buồng khay ~13 cm, chụp rõ 100% diện tích các hộc chứa vật tư.
* [ ] Đèn LED thanh chiếu sáng đồng bộ được điều khiển ổn định, không để xảy ra hiện tượng cháy sáng hoặc lóa quang học trên dụng cụ kim loại mạ crom (`TC-VIS-003`).
* [ ] Phân hệ AI kiểm đếm phân loại chính xác 3 trạng thái: `KHỚP`, `SAI LỆCH`, `KHÔNG XÁC ĐỊNH`; thời gian suy luận $\le 2.0\text{ giây}$.
* [ ] CSDL SQLite quản lý đầy đủ các bảng; hỗ trợ giao dịch ACID, kích hoạt `PRAGMA foreign_keys = ON;`, áp dụng Soft Delete khi thu hồi quyền người dùng.

### 1.3. Gói Nhận diện Khuôn mặt & Phân quyền (`DOD-003`) — Phụ trách: Nghị
* [ ] Camera 1 nhận diện khuôn mặt hoạt động ổn định ở khoảng cách $0.5 - 0.8\text{ m}$; thời gian nhận diện $\le 1.5\text{ giây}$.
* [ ] Tỷ lệ nhận diện sai FAR $\le 0.1\%$; cơ chế timeout 3.0s hoạt động chuẩn xác khi không phát hiện người dùng.
* [ ] Phân quyền đúng giữa `WORKER` (chỉ mượn/trả) và `SUPERVISOR` (mượn/trả, quản lý nhân sự, xác minh sai lệch).
* [ ] Chức năng đăng ký khuôn mặt mới lưu trữ vector chuẩn 512D, không lưu ảnh thô không bảo mật.

### 1.4. Gói Chuẩn hóa Lưu đồ & Trình bày (`DOD-004`) — Phụ trách: Hải
* [ ] Bộ 8 lưu đồ kỹ thuật từ `LD-00` đến `LD-07` được vẽ đúng quy chuẩn UML/BPMN, không còn 6 lỗi thiết kế kinh điển (không trộn cấp độ, không mờ điều kiện, không giao cắt dây nối, có chủ thể rõ ràng).
* [ ] Tất cả các sơ đồ Mermaid nhúng trong docs render chuẩn xác trên GitHub và IDE.

### 1.5. Gói Đo kiểm & Truy vết Lỗ hổng (`DOD-005`) — Phụ trách: Hiền
* [ ] 100% các yêu cầu trong SRS (`REQ-FR-xxx`, `REQ-NFR-xxx`) đều có ca kiểm chứng (`TC-xxx`) tương ứng.
* [ ] Toàn bộ 14 ca thử nghiệm thu trong `acceptance-tests.md` được lập trình kiểm thử tự động hoặc có biên bản chạy thử thực nghiệm đạt 100% Pass.
* [ ] Báo cáo phân tích khoảng trống (`gap-analysis.md`) không còn yêu cầu mồ côi hoặc thiết kế thừa.

---

## 2. Tiêu chuẩn Bàn giao Phát hành Hệ thống (System Release Gate DoD)

Hệ thống Tủ lưu trữ Vertical Carousel chỉ được coi là hoàn tất giai đoạn MVP v1.0 và đủ điều kiện đưa vào vận hành thử nghiệm tại phân xưởng khi thỏa mãn đồng thời:

1. **Khóa liên động an toàn:** 100% các bài test an toàn (E-STOP, chống kẹp cửa, khóa liên động quay, hãm phanh khi mất nguồn) đạt kết quả Pass không có ngoại lệ.
2. **Tuân thủ Phương án A:** Thử nghiệm kịch bản sai lệch sau lượt sửa sai thứ hai: hệ thống phải dừng phiên ngay lập tức, giữ nguyên khay, cửa đóng, lưu trạng thái `CHỜ XÁC MINH` kèm 3 ảnh đối chứng.
3. **Chạy liên tục không lỗi (Burn-in Test):** Hệ thống thực hiện liên tục 50 chu trình mượn/trả tự động không xảy ra lỗi truyền thông Modbus TCP, không kẹt cơ khí, không rò rỉ bộ nhớ RAM trên Raspberry Pi.
