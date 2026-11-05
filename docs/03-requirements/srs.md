# Đặc tả Yêu cầu Hệ thống (System Requirements Specification - SRS)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `03-requirements` |
| **Phạm vi áp dụng** | Toàn bộ yêu cầu chức năng (FR) và phi chức năng (NFR) cho MVP v1.0 |
| **Mã định danh liên quan** | `REQ-FR-001` đến `REQ-FR-010`, `REQ-NFR-001` đến `REQ-NFR-005` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Yêu cầu Chức năng (Functional Requirements - FR)

### `REQ-FR-001` · Xác thực sinh trắc học khuôn mặt người vận hành
* **Nguồn gốc:** `[GOAL-002]`, `[UC-002]`
* **Mô tả:** Hệ thống phải kích hoạt Camera 1 để phát hiện và so khớp khuôn mặt người đứng trước tủ với tập mẫu vector đặc trưng lưu trữ trong CSDL.
* **Tiêu chí nghiệm thu (Định lượng):**
  1. Thời gian trích xuất và đối chiếu vector khuôn mặt $\le 1.5\text{ giây}$.
  2. Tỷ lệ nhận diện sai (FAR) $\le 0.1\%$ và tỷ lệ từ chối sai (FRR) $\le 2.0\%$.
  3. Tự động ngắt Camera 1 và timeout sau $3.0\text{ giây}$ nếu không có khuôn mặt trong khung hình.

### `REQ-FR-002` · Quản trị phân quyền tài khoản và lưu vết kiểm toán
* **Nguồn gốc:** `[GOAL-002]`, `[UC-005]`, `[UC-006]`
* **Mô tả:** Hệ thống cho phép tài khoản Quản đốc (`SUPERVISOR`) tạo mới hồ sơ người dùng kèm vector khuôn mặt, và thu hồi quyền (`is_active = FALSE`).
* **Tiêu chí nghiệm thu (Định lượng):**
  1. Tuyệt đối cấm thao tác lệnh `DELETE` vật lý đối với bảng người dùng nhằm bảo toàn toàn vẹn khóa ngoại bảng lịch sử giao dịch.
  2. Mọi thay đổi quyền phải ghi log kiểm toán gồm: `supervisor_id`, `target_user_id`, `action`, `timestamp`.

### `REQ-FR-003` · Quản lý giỏ vật tư mượn/trả và tối ưu thứ tự khay
* **Nguồn gốc:** `[GOAL-001]`, `[UC-003]`, `[UC-004]`
* **Mô tả:** Ứng dụng Kiosk Web UI cho phép chọn nhiều vật tư trong một phiên; tự động nhóm các vật tư trong cùng khay và tính toán thứ tự xoay khay có tổng quãng đường di chuyển của xích tải ngắn nhất.
* **Tiêu chí nghiệm thu (Định lượng):**
  1. Hỗ trợ chọn danh mục lên tới 20 vật tư trong 1 giỏ giao dịch.
  2. Thời gian tính toán thuật toán sắp xếp khay $\le 100\text{ ms}$.

### `REQ-FR-004` · Điều khiển chuyển động xoay khay Servo & Khóa liên động
* **Nguồn gốc:** `[GOAL-001]`, `[GOAL-004]`, `[UC-003]`
* **Mô tả:** PLC điều khiển Servo Panasonic MINAS A5 quay đưa khay mục tiêu đến vị trí buồng thao tác, chỉ thực hiện khi cửa đã đóng hoàn toàn.
* **Tiêu chí nghiệm thu (Định lượng):**
  1. Cơ cấu xích di chuyển êm, dừng chính xác tại vị trí cữ với sai số cơ khí $\le \pm 2\text{ mm}$.
  2. Tiếp điểm hành trình cửa phải thông mạch (ĐÓNG HẾT); nếu cửa hở dù chỉ $2\text{ mm}$, ngắt ngay lập tức xung cấp cho Servo Driver.
  3. Tín hiệu xác nhận khay đến nơi phải thỏa mãn đồng thời: Servo xuất tín hiệu `INP` và cảm biến định vị khay vật lý tác động.

### `REQ-FR-005` · Điều khiển cửa tự động trục vít me bi & Chống kẹp an toàn
* **Nguồn gốc:** `[GOAL-004]`, `[UC-003]`, `[UC-004]`
* **Mô tả:** PLC điều khiển động cơ bước quay trục vít me kéo cửa đóng/mở theo lệnh từ Raspberry Pi, tích hợp bảo vệ chống kẹp an toàn.
* **Tiêu chí nghiệm thu (Định lượng):**
  1. Thời gian mở hết hoặc đóng hết cửa trong khoảng $2.0 \pm 0.5\text{ giây}$.
  2. Khi cửa đang đóng, nếu mành quang an toàn phát hiện vật cản: động cơ bước dừng trong vòng $\le 50\text{ ms}$ và lập tức đảo chiều mở ra.
  3. Tuyệt đối không tự động đóng cửa dựa vào bộ đếm thời gian (timer 60s); cửa chỉ đóng khi người dùng nhấn nút `HOÀN TẤT` trên màn hình.

### `REQ-FR-006` · Điều khiển chiếu sáng đồng bộ và thu nhận ảnh buồng khay
* **Nguồn gốc:** `[GOAL-003]`, `[UC-003]`, `[UC-004]`
* **Mô tả:** Hệ thống kích hoạt đèn LED chiếu sáng tán xạ buồng khay trước khi Camera 2 chụp ảnh, loại bỏ bóng đổ và chống lóa bề mặt kim loại.
* **Tiêu chí nghiệm thu (Định lượng):**
  1. Đèn LED bật trước khi trập camera hoạt động ít nhất $200\text{ ms}$ để độ phơi sáng cảm biến CMOS ổn định.
  2. Chụp đủ 2 bức ảnh cho mỗi chu trình khay: `IMG_PRE` (trước mở cửa) và `IMG_POST` (sau đóng cửa), lưu trữ với độ phân giải tối thiểu 1080p.

### `REQ-FR-007` · Phân tích thị giác máy tính kiểm đếm Poka-Yoke
* **Nguồn gốc:** `[GOAL-003]`, `[UC-003]`, `[UC-004]`
* **Mô tả:** Module AI thị giác so sánh ảnh `IMG_PRE` và `IMG_POST`, xác định sự thay đổi số lượng vật tư tại từng hộc định hình trong khay và phân loại 3 trạng thái kết quả.
* **Tiêu chí nghiệm thu (Định lượng):**
  1. Thời gian suy luận phân tích kiểm đếm $\le 2.0\text{ giây}$ trên Raspberry Pi.
  2. Phân loại dứt khoát 3 kết quả: `KHỚP`, `SAI LỆCH`, `KHÔNG XÁC ĐỊNH`. Độ tin cậy (confidence score) $\ge 0.90$ mới được kết luận là `KHỚP`.

### `REQ-FR-008` · Xử lý sai lệch theo Phương án A (Cách ly sự cố)
* **Nguồn gốc:** `[GOAL-005]`, `[UC-007]`
* **Mô tả:** Khi kết quả kiểm đếm là `SAI LỆCH`, hệ thống cho phép sửa sai 1 lần; nếu vẫn sai sau lượt sửa, dừng toàn bộ phiên làm việc và đóng băng giao dịch ở trạng thái `CHỜ XÁC MINH`.
* **Tiêu chí nghiệm thu (Định lượng):**
  1. Số lượt mở cửa sửa sai tối đa: đúng 01 lần.
  2. Nếu lần 2 vẫn sai: KHÔNG tự động chuyển khay tiếp theo, KHÔNG tự động quay về Home, khóa tủ ở trạng thái dừng an toàn, còi báo 3 tiếng kéo dài.
  3. Bản ghi giao dịch được gắn trạng thái `PENDING_VERIFICATION`, lưu trữ đường dẫn ảnh Pre, Post và Post-Retry.

### `REQ-FR-009` · Giao diện tra soát và giải tỏa giao dịch của Quản đốc
* **Nguồn gốc:** `[GOAL-005]`, `[UC-007]`
* **Mô tả:** Quản đốc phân xưởng có màn hình riêng để xem lại bằng chứng hình ảnh và đưa ra quyết định phê duyệt số lượng thực tế.
* **Tiêu chí nghiệm thu (Định lượng):**
  1. Hiển thị song song ảnh `IMG_PRE`, ảnh `IMG_POST` và bảng so sánh số lượng chênh lệch.
  2. Khi Quản đốc xác nhận phê duyệt, CSDL cập nhật tồn kho chính thức và chuyển trạng thái giao dịch sang `RESOLVED`.

### `REQ-FR-010` · Giám sát dừng khẩn cấp E-STOP và Chu trình tìm Home an toàn
* **Nguồn gốc:** `[GOAL-004]`, `[UC-001]`, `[UC-008]`
* **Mô tả:** Giám sát trạng thái nút E-STOP cơ học và thực hiện chu trình tìm Home an toàn theo 2 pha khi khởi động lại.
* **Tiêu chí nghiệm thu (Định lượng):**
  1. Thời gian cắt nguồn động lực servo khi nhấn E-STOP $\le 20\text{ ms}$ (ngắt bằng tiếp điểm rơ le an toàn phần cứng).
  2. Chu trình Homing chỉ chạy khi cửa đã đóng 100%, tốc độ quay JOG $\le 10\text{ rpm}$ đến khi chạm cảm biến Home và bắt điểm gốc Z-phase.

---

## 2. Yêu cầu Phi Chức năng (Non-Functional Requirements - NFR)

### `REQ-NFR-001` · Hiệu năng và Thời gian đáp ứng (Performance & Responsiveness)
* **Chỉ tiêu:** Thời gian quay khay trung bình giữa 2 vị trí liền kề $\le 6.0\text{ giây}$; quay nửa vòng tủ tối đa $\le 15.0\text{ giây}$.
* **Độ trễ truyền thông:** Độ trễ trao đổi gói tin Modbus TCP giữa Pi và PLC qua cáp mạng Ethernet nội bộ $\le 20\text{ ms}$.

### `REQ-NFR-002` · An toàn cơ điện & Bảo toàn tải trọng (Safety & Load Retention)
* **Chỉ tiêu:** Khi mất nguồn điện đột ngột trong lúc tủ đang xoay với tải trọng lệch tâm tối đa ($15\text{ kg/khay}$ ở một vế), cơ cấu phanh từ tích hợp và mạch Dynamic Brake phải hãm dừng và giữ đứng yên xích tải trong quãng đường trôi $\le 10\text{ mm}$, tuyệt đối không để xảy ra hiện tượng rơi tự do trôi xích.
* **Bộ lưu điện (UPS):** Khuyến nghị trang bị bộ nguồn dự phòng UPS 24VDC/220VAC nuôi PLC và Pi tối thiểu 5 phút để ghi snapshot dữ liệu khi mất điện lưới.

### `REQ-NFR-003` · Độ tin cậy thị giác quang học (Vision Robustness)
* **Chỉ tiêu:** Thuật toán kiểm đếm phải hoạt động ổn định với bề mặt dụng cụ thép sáng bóng mạ crom (Chrome-Vanadium) dưới ánh sáng đèn xưởng từ 300 đến 1000 Lux nhờ buồng thao tác che chắn quang học và đèn LED tán xạ bên trong.

### `REQ-NFR-004` · Nghiêm cấm tự động đóng cửa theo thời gian (Safety Interlock Policy)
* **Quy chuẩn an toàn:** Bắt buộc tuân thủ nguyên tắc an toàn công nghiệp: Không bao giờ đóng cửa tự động chỉ dựa vào việc hết thời gian (timer timeout). Cửa chuyển động ép cơ khí vít me có lực đẩy lớn, chỉ được kích hoạt đóng khi có chủ đích của con người hoặc qua cơ chế giám sát mành quang đạt chuẩn SIL-2 / PL-d.

### `REQ-NFR-005` · Tính toàn vẹn dữ liệu & Idempotent Protocol
* **Chỉ tiêu:** Mọi gói tin điều khiển gửi từ Pi xuống PLC phải chứa `Transaction_ID` duy nhất (Nonce). PLC lưu trữ mã `Last_Executed_ID` và từ chối thực thi lại nếu nhận trùng mã do truyền thông bị trễ (Idempotent execution).

---

## 3. Ma trận tham chiếu & Truy vết liên quan

| Mã Yêu cầu | Thuộc tính | Mã Mục tiêu / UC | Module đáp ứng | Ca kiểm chứng |
|:---:|:---:|---|---|---|
| `REQ-FR-001` | Chức năng | `[GOAL-002]`, `[UC-002]` | `MOD-AUTH` | `[TC-AUTH-001]` |
| `REQ-FR-002` | Chức năng | `[GOAL-002]`, `[UC-005]` | `MOD-DATA` | `[TC-AUTH-002]` |
| `REQ-FR-003` | Chức năng | `[GOAL-001]`, `[UC-003]` | `MOD-APP` | `[TC-APP-001]` |
| `REQ-FR-004` | Chức năng | `[GOAL-001]`, `[UC-003]` | `MOD-PLC-MOTION` | `[TC-MOV-001]` |
| `REQ-FR-005` | Chức năng | `[GOAL-004]`, `[UC-003]` | `MOD-PLC-DOOR` | `[TC-SAF-001]` |
| `REQ-FR-006` | Chức năng | `[GOAL-003]`, `[UC-003]` | `MOD-VISION` | `[TC-VIS-002]` |
| `REQ-FR-007` | Chức năng | `[GOAL-003]`, `[UC-003]` | `MOD-VISION` | `[TC-VIS-001]` |
| `REQ-FR-008` | Chức năng | `[GOAL-005]`, `[UC-007]` | `MOD-APP`, `MOD-PLC-MOTION` | `[TC-EXC-001]` |
| `REQ-FR-009` | Chức năng | `[GOAL-005]`, `[UC-007]` | `MOD-APP`, `MOD-DATA` | `[TC-EXC-002]` |
| `REQ-FR-010` | Chức năng | `[GOAL-004]`, `[UC-001]` | `MOD-PLC-SAFETY` | `[TC-SAF-002]` |
| `REQ-NFR-001` | Phi chức năng | `[GOAL-001]` | `MOD-PLC-MOTION` | `[TC-MOV-002]` |
| `REQ-NFR-002` | Phi chức năng | `[GOAL-004]` | `MOD-PLC-SAFETY` | `[TC-SAF-003]` |
| `REQ-NFR-003` | Phi chức năng | `[GOAL-003]` | `MOD-VISION` | `[TC-VIS-003]` |
| `REQ-NFR-004` | Phi chức năng | `[GOAL-004]` | `MOD-PLC-DOOR` | `[TC-SAF-001]` |
| `REQ-NFR-005` | Phi chức năng | `[GOAL-001]`, `[GOAL-005]` | `MOD-COMM` | `[TC-COMM-001]` |
