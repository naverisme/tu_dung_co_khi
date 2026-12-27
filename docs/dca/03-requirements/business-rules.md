# Quy tắc Nghiệp vụ & Bảng Quyết định (Business Rules & DMN)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `03-requirements` |
| **Phạm vi áp dụng** | Quy tắc logic nghiệp vụ, điều kiện chuyển mạch và an toàn của hệ thống |
| **Mã định danh liên quan** | `BR-001` đến `BR-010`, `DMN-001` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Danh mục Quy tắc Nghiệp vụ Cốt lõi (Business Rules)

| Mã quy tắc | Tên quy tắc | Phát biểu điều kiện và Logic nghiệp vụ có tính ràng buộc |
|:---:|---|---|
| **`BR-001`** | **Phiên độc quyền (Exclusive Session)** | Tại một thời điểm, hệ thống chỉ chấp nhận duy nhất 01 phiên làm việc hợp lệ (`active_session`). Không cho phép đăng nhập mới hoặc kích hoạt thao tác khác khi phiên hiện tại chưa kết thúc hoàn toàn hoặc chưa bị hủy bỏ hợp lệ. |
| **`BR-002`** | **Liên động an toàn quay tủ (Motion Guard)** | Cơ cấu tủ xoay Servo chỉ được phép nhận lệnh di chuyển khi và chỉ khi: Tiếp điểm hành trình cửa = ĐÓNG HẾT (`DOOR_CLOSED = TRUE`), Mạch dừng khẩn cấp = ĐÓNG (`ESTOP_OK = TRUE`), Cảm biến an toàn buồng khay không phát hiện vật tư nhô ra ngoài mép. Bất kỳ sự vi phạm nào lập tức ngắt xung điều khiển. |
| **`BR-003`** | **Điều kiện mở cửa thao tác (Door Open Guard)** | Cửa buồng thao tác chỉ được mở khi và chỉ khi: Khay mục tiêu đã dừng tại vị trí thao tác, Servo báo `INP = TRUE`, Cảm biến định vị khay vật lý tác động, Phanh từ đã đóng giữ rotor, Ảnh `IMG_PRE` đã được Camera 2 chụp và lưu trữ thành công. |
| **`BR-004`** | **Điều kiện đóng cửa thao tác (Door Close Guard)** | Cửa buồng thao tác chỉ được đóng khi: Người dùng chủ động chạm nút `HOÀN TẤT` trên màn hình Kiosk VÀ chùm tia mành quang an toàn thông suốt (không có tay người hoặc chướng ngại vật). |
| **`BR-005`** | **Cấm tự đóng cửa theo Timer (Anti-Auto-Close)** | Hết thời gian thao tác chuẩn ($60\text{ giây}$) mà người dùng chưa nhấn `HOÀN TẤT`, hệ thống kích hoạt còi cảnh báo ngắt quãng và nhấp nháy màn hình; **TUYỆT ĐỐI KHÔNG TỰ ĐỘNG ĐÓNG CỬA** chỉ vì hết giờ. |
| **`BR-006`** | **Phân loại 3 trạng thái kiểm đếm** | Kết quả đối soát thị giác giữa `IMG_PRE` và `IMG_POST` bắt buộc phải phân loại thành 1 trong 3 trạng thái duy nhất: `KHỚP (MATCH)` (số lượng thay đổi trùng 100% với đăng ký), `SAI LỆCH (MISMATCH)` (thiếu, thừa hoặc sai loại), hoặc `KHÔNG XÁC ĐỊNH (UNDETERMINED)` (ảnh mờ, chói sáng, không trích xuất được đặc trưng). |
| **`BR-007`** | **Xử lý sai lệch theo Phương án A** | Khi kết quả kiểm đếm là `SAI LỆCH`, cho phép người dùng mở cửa sửa sai đúng 01 lần. Nếu lần sửa thứ hai vẫn `SAI LỆCH`: Hệ thống dừng phiên ngay lập tức, giữ nguyên cửa đóng, KHÔNG chuyển khay tiếp theo, KHÔNG tự động quay về Home, lưu bản ghi giao dịch ở trạng thái `CHỜ XÁC MINH (PENDING_VERIFICATION)` để Quản đốc xử lý. |
| **`BR-008`** | **Bảo toàn lịch sử tài khoản (Soft Delete)** | Khi Quản đốc thu hồi quyền của người dùng, hệ thống chỉ cập nhật cờ `is_active = FALSE`. Tuyệt đối cấm xóa bản ghi (`DELETE FROM users`) để đảm bảo tính toàn vẹn của khóa ngoại và lịch sử mượn/trả trong quá khứ. |
| **`BR-009`** | **Bảo toàn tính nhất quán tồn kho** | Số lượng tồn kho chính thức trong CSDL chỉ được phép cập nhật tăng/giảm khi kết quả kiểm đếm là `KHỚP` hoặc khi có lệnh phê duyệt ký số của Quản đốc trong quy trình xác minh sai lệch. |
| **`BR-010`** | **Quy trình tái thiết lập sau E-STOP** | Sau khi nút E-STOP được xoay nhả và mạch an toàn được reset, hệ thống không tự động tiếp tục chuyển động dang dở. Bắt buộc người vận hành phải kích hoạt chu trình tìm Home an toàn ở tốc độ chậm để tái xác nhận toạ độ gốc trước khi nhận bất kỳ lệnh gọi khay nào. |

---

## 2. Bảng Quyết định Xử lý Kiểm đếm Thị giác (DMN Decision Table - `DMN-001`)

*Hit Policy: Unique (U)*

| Điều kiện 1: Kết quả đối soát ảnh | Điều kiện 2: Lượt kiểm tra | Hành động 1: Cập nhật CSDL Tồn kho | Hành động 2: Trạng thái Giao dịch | Hành động 3: Thao tác Cơ cấu tiếp theo |
|---|---|---|---|---|
| `KHỚP (MATCH)` | Bất kỳ (Lần 1 hoặc Lần 2) | Cập nhật tăng/giảm tồn kho chính thức | `HOÀN THÀNH (COMPLETED)` | Cho phép phục vụ khay tiếp theo hoặc kết thúc phiên |
| `SAI LỆCH (MISMATCH)` | Lần 1 | Không cập nhật | `ĐANG SỬA SAI (RETRYING)` | Cảnh báo màn hình, mở lại cửa cho công nhân sửa sai |
| `SAI LỆCH (MISMATCH)` | Lần 2 (Sau lượt sửa) | Không cập nhật | `CHỜ XÁC MINH (PENDING_VERIF)` | Dừng phiên, khóa chuyển động, báo còi, chờ Quản đốc (Phương án A) |
| `KHÔNG XÁC ĐỊNH (UNDET)` | Lần 1 | Không cập nhật | `CHỤP LẠI (RE_CAPTURING)` | Bật đèn tăng cường độ, chụp lại ảnh buồng khay |
| `KHÔNG XÁC ĐỊNH (UNDET)` | Lần 2 (Chụp lại vẫn lỗi) | Không cập nhật | `CHỜ XÁC MINH (PENDING_VERIF)` | Dừng phiên, giữ cửa đóng, ghi nhận lỗi quang học/AI |

---

## 3. Ma trận tham chiếu & Truy vết liên quan

| Mã Quy tắc | Yêu cầu nghiệp vụ liên quan | Ca kiểm chứng liên quan |
|:---:|---|---|
| `BR-001` | `[REQ-FR-001]`, `[REQ-FR-003]` | `[TC-AUTH-001]` |
| `BR-002` | `[REQ-FR-004]`, `[REQ-NFR-002]` | `[TC-SAF-001]` |
| `BR-003` | `[REQ-FR-005]`, `[REQ-FR-006]` | `[TC-MOV-001]` |
| `BR-004` | `[REQ-FR-005]`, `[REQ-NFR-004]` | `[TC-SAF-001]` |
| `BR-005` | `[REQ-NFR-004]` | `[TC-SAF-001]` |
| `BR-006` | `[REQ-FR-007]` | `[TC-VIS-001]` |
| `BR-007` | `[REQ-FR-008]` | `[TC-EXC-001]` |
| `BR-008` | `[REQ-FR-002]` | `[TC-AUTH-002]` |
| `BR-009` | `[REQ-FR-007]`, `[REQ-FR-009]` | `[TC-APP-001]` |
| `BR-010` | `[REQ-FR-010]`, `[REQ-NFR-002]` | `[TC-SAF-002]` |
