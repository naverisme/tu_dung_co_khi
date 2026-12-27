# Phạm vi Phiên bản & Ranh giới Hệ thống (Scope)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `01-product` |
| **Phạm vi áp dụng** | Phiên bản MVP v1.0 · Tủ lưu trữ tự động Vertical Carousel |
| **Mã định danh liên quan** | `GOAL-001`, `GOAL-002`, `GOAL-003`, `GOAL-004`, `GOAL-005` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Mục đích tài liệu

Tài liệu này xác định ranh giới kỹ thuật rõ ràng của phiên bản đầu (MVP v1.0), chỉ rõ những gì nằm trong phạm vi phát triển bắt buộc (In-Scope), những gì dứt khoát bị loại trừ (Out-of-Scope) để đảm bảo an toàn cơ điện tử, tối ưu nguồn lực và tránh việc mở rộng tính năng không kiểm soát.

---

## 2. Hạng mục trong phạm vi triển khai (In-Scope - MVP v1.0)

### 2.1. Phân hệ Cơ điện tử & Điều khiển chuyển động (PLC & Motion)
* Cơ cấu tủ xoay nhiều tầng khay dạng Vertical Carousel, truyền động xích vòng khép kín.
* Động cơ Servo Panasonic MINAS A5 công suất phù hợp kết hợp hộp giảm tốc cơ khí tỉ số truyền 1:20, tích hợp phanh từ giữ tải tĩnh.
* PLC công nghiệp (Panasonic FP-X hoặc tương đương) đóng vai trò điều khiển thời gian thực (Real-time Controller), quản lý chu trình phát xung điều khiển servo, đọc các công tắc hành trình giới hạn (Limit switches), tín hiệu dừng khẩn cấp (E-STOP) và đèn tháp/còi báo.
* Cửa khoang thao tác tự động vận hành bằng động cơ bước (Stepper Motor) dẫn động trục vít me bi (Ball screw), có 2 cảm biến hành trình xác định trạng thái mở hết (Fully Opened) và đóng hết (Fully Closed).
* Đèn LED thanh (LED Light Bar) chiếu sáng buồng thao tác, được kích hoạt đồng bộ trước khi Camera 2 chụp ảnh.

### 2.2. Phân hệ Máy tính nhúng & Giao diện người máy (Edge PC & HMI)
* Máy tính nhúng Raspberry Pi 4 (hoặc tương đương) chạy hệ điều hành Linux nhúng.
* Ứng dụng Kiosk Web UI hiển thị trên màn hình cảm ứng điện dung đặt tại mặt trước tủ.
* Cơ sở dữ liệu quan hệ cục bộ SQLite quản lý danh mục vật tư, vị trí khay, tài khoản người dùng, ma trận phân quyền và lịch sử giao dịch.
* Giao tiếp hai chiều với PLC qua chuẩn công nghiệp (Modbus TCP/Ethernet hoặc Socket TCP) với cơ chế đảm bảo tính duy nhất của mã giao dịch (Idempotent Request Nonce).

### 2.3. Phân hệ Thị giác máy tính (Computer Vision)
* **Camera 1 (Facial Recognition):** Đặt tại mặt trước tủ đối diện mặt người thao tác, thực hiện phát hiện và trích xuất vector khuôn mặt để xác thực danh tính và phân quyền (Nhân viên mượn/trả hoặc Quản đốc).
* **Camera 2 (Inventory Poka-Yoke):** Đặt phía trên buồng thao tác, thu nhận ảnh hiện trạng khay vật tư. Thực hiện kiểm đếm 2 lần (trước khi cho phép thao tác và sau khi cửa đóng lại).
* **Phân loại 3 trạng thái kiểm đếm:**
  1. `KHỚP (MATCH)`: Số lượng và loại vật tư trùng khớp với danh sách giao dịch.
  2. `SAI LỆCH (MISMATCH)`: Có sự sai khác về số lượng/loại vật tư.
  3. `KHÔNG XÁC ĐỊNH (UNDETERMINED)`: Ảnh mờ, thiếu sáng, bị che khuất hoặc lỗi thuật toán; kích hoạt luồng chụp lại hoặc kiểm tra chất lượng ảnh.

### 2.4. Quy trình nghiệp vụ & Ngoại lệ
* Quy trình mượn vật tư theo danh sách chọn trước.
* Quy trình trả vật tư (cho phép trả đủ hoặc trả một phần các vật tư đang mượn).
* **Quy tắc xử lý sai sót theo Phương án A:**
  - Nếu kết quả kiểm đếm sau thao tác là `SAI LỆCH`: Hệ thống cảnh báo trên giao diện và cho phép người dùng mở cửa sửa sai đúng 01 lần.
  - Nếu sau lượt sửa sai mà kết quả vẫn `SAI LỆCH`: Hệ thống khóa chuyển động tiếp theo, không tự động quay về Home, đóng phiên và lưu giao dịch ở trạng thái `CHỜ XÁC MINH` kèm hình ảnh bằng chứng để Quản đốc vào giải quyết.
* Chức năng dành cho Quản đốc:
  - Đăng ký hồ sơ và chụp mẫu khuôn mặt người dùng mới.
  - Thu hồi / vô hiệu hóa quyền của người dùng (vẫn lưu vết lịch sử mượn trả cũ).
  - Tra soát và xác nhận các giao dịch rơi vào trạng thái `CHỜ XÁC MINH`.

---

## 3. Hạng mục ngoài phạm vi (Out-of-Scope - Không thực hiện ở MVP v1.0)

```mermaid
graph LR
    subgraph IN_SCOPE["Trong phạm vi v1.0 (In-Scope)"]
        direction TB
        A1["Xoay khay đơn tuần tự"]
        A2["Xác thực khuôn mặt 1 người"]
        A3["Kiểm đếm dụng cụ nguyên chiếc"]
        A4["Xử lý ngoại lệ Phương án A"]
        A5["CSDL SQLite cục bộ"]
    end
    subgraph OUT_OF_SCOPE["Ngoài phạm vi v1.0 (Out-of-Scope)"]
        direction TB
        B1["Tự đóng cửa theo Timer 60s"]
        B2["Xác thực nhiều người cùng lúc"]
        B3["Đếm ốc vít / bu lông đổ đống"]
        B4["Tự động chuyển khay khi đang sai lệch"]
        B5["Đồng bộ Cloud đa chi nhánh"]
    end
```

1. **Tuyệt đối không tự động đóng cửa dựa vào Timer (Hết giờ 60 giây):** Hết thời gian 60s chỉ kích hoạt cảnh báo nhắc nhở bằng còi/màn hình. Cửa chỉ được đóng khi người dùng nhấn nút `HOÀN TẤT` hoặc có lệnh an toàn chuyên biệt.
2. **Không phục vụ đồng thời nhiều người dùng:** Tại một thời điểm, chỉ có 01 phiên làm việc duy nhất nắm giữ quyền điều khiển cơ cấu tủ và cơ sở dữ liệu.
3. **Không kiểm đếm các chi tiết rời đổ đống:** Hệ thống không cam kết đếm chính xác bu lông, đai ốc, long đền để lẫn lộn; các vật tư này phải được đóng gói theo hộp chuẩn hoặc dùng khay định hình chuyên dụng.
4. **Không tự động di chuyển khay tiếp theo khi phiên trước chưa giải quyết xong:** Khi có giao dịch bị ghi nhận `CHỜ XÁC MINH`, hệ thống ngừng toàn bộ chuỗi di chuyển còn lại của phiên để bảo toàn tính toàn vẹn dữ liệu.
5. **Không hỗ trợ kết nối Cloud phụ thuộc:** Hệ thống phải vận hành độc lập và ổn định 100% trong mạng LAN nội bộ nhà máy mà không cần kết nối Internet ra bên ngoài.

---

## 4. Ma trận tham chiếu & Truy vết liên quan

| Hạng mục phạm vi | Trạng thái | Mã yêu cầu liên quan |
|---|:---:|---|
| Điều khiển xoay servo theo khay | In-Scope | `[REQ-FR-004](../03-requirements/srs.md#req-fr-004)` |
| Cửa vít me tự động & liên động an toàn | In-Scope | `[REQ-FR-005](../03-requirements/srs.md#req-fr-005)` |
| Thị giác Poka-Yoke 2 lớp | In-Scope | `[REQ-FR-006](../03-requirements/srs.md#req-fr-006)` |
| Phương án A khi sai sau 1 lượt sửa | In-Scope | `[REQ-FR-008](../03-requirements/srs.md#req-fr-008)` |
| Đóng cửa tự động theo Timer 60s | **Out-of-Scope (Bị cấm)** | `[REQ-NFR-004](../03-requirements/srs.md#req-nfr-004)` |
