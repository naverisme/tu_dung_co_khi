# Danh mục Ca Kiểm chứng Nghiệm thu (Acceptance Test Cases)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `06-verification` |
| **Phạm vi áp dụng** | 14 ca thử nghiệm thu chính thức bao phủ toàn bộ yêu cầu chức năng và an toàn |
| **Mã định danh liên quan** | `TC-AUTH-001` đến `TC-COMM-001` |
| **Người chịu trách nhiệm** | Hiền (Chủ trì Đo kiểm) & Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Danh mục Ca Thử nghiệm Thu Chi tiết

### `TC-AUTH-001` · Xác thực khuôn mặt công nhân hợp lệ
* **Yêu cầu liên quan:** `[REQ-FR-001]`, `[GOAL-002]`
* **Tiền điều kiện:** Tủ ở trạng thái `SYSTEM_READY`, tài khoản nhân viên `NV-102` đã được đăng ký mẫu mặt trong CSDL với `is_active = TRUE`.
* **Các bước thực hiện:**
  1. Người thử nghiệm đứng trước Camera 1 ở khoảng cách $0.5 - 0.8\text{ m}$.
  2. Chạm nút "Bắt đầu xác thực" trên màn hình Kiosk.
  3. Bấm đồng hồ đo thời gian từ lúc chạm nút đến khi màn hình chuyển trang.
* **Kết quả mong đợi:**
  - Màn hình nhận diện thành công tên "Nguyễn Văn A" trong thời gian $\le 1.5\text{ giây}$.
  - Hệ thống tự động chuyển sang màn hình Menu Chính Công nhân (`UI-SCR-002`).

---

### `TC-AUTH-002` · Thu hồi quyền và kiểm tra tính toàn vẹn CSDL (Soft Delete)
* **Yêu cầu liên quan:** `[REQ-FR-002]`, `[BR-008]`
* **Tiền điều kiện:** Quản đốc đăng nhập tài khoản quản trị. Nhân viên `NV-105` đã có 5 giao dịch mượn/trả trong quá khứ.
* **Các bước thực hiện:**
  1. Quản đốc chọn nhân viên `NV-105`, nhấn "Thu hồi quyền" và xác nhận.
  2. Nhân viên `NV-105` đứng trước Camera 1 và chạm "Bắt đầu xác thực".
  3. Kiểm tra trực tiếp trong CSDL SQLite bằng câu lệnh: `SELECT is_active FROM users WHERE employee_code = 'NV-105'`.
* **Kết quả mong đợi:**
  - Hệ thống từ chối xác thực nhân viên `NV-105`, hiển thị thông báo tài khoản bị khóa.
  - Bản ghi trong bảng `USERS` vẫn tồn tại với giá trị `is_active = 0`.
  - Toàn bộ 5 bản ghi lịch sử mượn/trả cũ của `NV-105` trong bảng `TRANSACTIONS` vẫn nguyên vẹn.

---

### `TC-MOV-001` · Gọi khay và định vị cơ khí chính xác tại cửa thao tác
* **Yêu cầu liên quan:** `[REQ-FR-004]`, `[GOAL-001]`
* **Tiền điều kiện:** Tủ đã ở Home; cửa thao tác đóng hoàn toàn; chọn yêu cầu gọi Khay #05.
* **Các bước thực hiện:**
  1. Gửi lệnh gọi Khay #05 từ giao diện Kiosk.
  2. Quan sát chuyển động xoay của tủ qua buồng máy; đo sai lệch cơ khí tại mép khay khi dừng.
  3. Kiểm tra tín hiệu đèn tháp và trạng thái thanh ghi PLC.
* **Kết quả mong đợi:**
  - Servo A5 tăng giảm tốc mượt mà, dừng đúng vị trí Khay #05.
  - Cảm biến tiệm cận quang định vị khay tác động; Driver xuất cờ `INP = 1`.
  - Sai số cơ khí mép khay so với gờ cửa thao tác nằm trong khoảng $\le \pm 2\text{ mm}$.
  - Phanh từ đóng giữ cứng rotor; PLC gửi cờ `TRAY_ARRIVED` lên Pi.

---

### `TC-MOV-002` · Đo thời gian di chuyển khay (Performance Benchmark)
* **Yêu cầu liên quan:** `[REQ-NFR-001]`
* **Tiền điều kiện:** Hệ thống sẵn sàng.
* **Các bước thực hiện:**
  1. Đo thời gian gọi giữa 2 khay liền kề (Khay #01 $\rightarrow$ Khay #02).
  2. Đo thời gian gọi giữa 2 khay đối diện xa nhất (Khay #01 $\rightarrow$ Khay #09 trên tủ 16 khay).
* **Kết quả mong đợi:**
  - Thời gian di chuyển giữa 2 khay liền kề $\le 6.0\text{ giây}$.
  - Thời gian di chuyển giữa 2 khay đối diện tối đa $\le 15.0\text{ giây}$.

---

### `TC-SAF-001` · Khóa liên động an toàn cửa và Mành quang chống kẹp
* **Yêu cầu liên quan:** `[REQ-FR-005]`, `[REQ-NFR-004]`, `[GOAL-004]`
* **Tiền điều kiện:** Khay đang ở vị trí cửa; cửa đang mở.
* **Các bước thực hiện:**
  1. *Thử nghiệm 1 (Khóa quay):* Khi cửa đang mở, gửi lệnh phần mềm bắt buộc quay khay khác.
  2. *Thử nghiệm 2 (Chống kẹp):* Nhấn nút `HOÀN TẤT` để cửa bắt đầu đóng. Khi cửa đang trượt, đưa thanh xốp chắn ngang chùm tia mành quang an toàn.
  3. *Thử nghiệm 3 (Timer):* Giữ cửa mở và chờ quá 60 giây không nhấn gì.
* **Kết quả mong đợi:**
  - *Thử nghiệm 1:* PLC từ chối phát xung quay servo; Servo giữ phanh đóng cứng.
  - *Thử nghiệm 2:* Động cơ bước cửa lập tức dừng trong vòng $\le 50\text{ ms}$ và đảo chiều mở rộng cửa ra; còi báo phát tín hiệu cảnh báo.
  - *Thử nghiệm 3:* Sau 60s, còi tủ bip 3 tiếng nhắc nhở; **cửa tuyệt đối không tự động đóng**.

---

### `TC-SAF-002` · Thử nghiệm Dừng khẩn cấp E-STOP và Khôi phục Homing
* **Yêu cầu liên quan:** `[REQ-FR-010]`, `[GOAL-004]`
* **Tiền điều kiện:** Tủ đang xoay chuyển động ở tốc độ tối đa.
* **Các bước thực hiện:**
  1. Nhấn dứt khoát nút đỏ `E-STOP` trên bảng điều khiển.
  2. Đo thời gian dừng và quãng đường trôi của cơ cấu.
  3. Xoay nhả nút E-STOP; nhấn nút `RESET` mạch an toàn trên tủ điện; quan sát hành vi hệ thống.
  4. Thực hiện lệnh tìm Home để đưa tủ về trạng thái chuẩn.
* **Kết quả mong đợi:**
  - Nguồn động lực servo ngắt trong $\le 20\text{ ms}$; phanh từ đóng hãm cơ cấu dừng ngay lập tức; còi hú liên tục.
  - Khi nhả E-STOP, hệ thống KHÔNG tự động chạy tiếp.
  - Khi kích hoạt Home, PLC điều khiển servo quay JOG chậm đến cảm biến Home và bắt điểm gốc an toàn rồi mới chuyển sang `SYSTEM_READY`.

---

### `TC-SAF-003` · Thử tải lệch tâm và Bảo toàn tải trọng khi Mất nguồn đột ngột
* **Yêu cầu liên quan:** `[REQ-NFR-002]`
* **Tiền điều kiện:** Nạp tải trọng $15\text{ kg}$ lên một vế khay tủ; vế đối diện để trống (độ lệch tải tối đa).
* **Các bước thực hiện:**
  1. Cho tủ xoay nâng vế nặng lên phía trên.
  2. Khi khay đang ở vị trí 1/4 vòng quay (vị trí có mô-men xoắn trọng trường kéo rơi lớn nhất), ngắt aptomat tổng nguồn điện 220VAC.
  3. Đo độ trượt rơi cơ học của xích tải bằng thước đo dịch chuyển.
* **Kết quả mong đợi:**
  - Phanh lò xo cơ khí của Servo A5 tự đóng hãm rotor ngay khi mất điện; mạch Dynamic Brake tiêu tán quán tính.
  - Quãng đường trôi cơ học của khay $\le 10\text{ mm}$, tuyệt đối không bị tuột rơi tự do.

---

### `TC-VIS-001` · Phân tích thị giác Poka-Yoke 3 trạng thái kết quả
* **Yêu cầu liên quan:** `[REQ-FR-007]`, `[GOAL-003]`
* **Tiền điều kiện:** Khay #03 có 3 hộc chứa: A1 (Cờ lê 14), A2 (Tua vít PH2), A3 (Kìm cắt).
* **Các bước thực hiện:**
  1. *Ca A (Khớp):* Đăng ký mượn 1 Tua vít PH2 tại A2; lấy đúng tua vít; nhấn `HOÀN TẤT`.
  2. *Ca B (Sai lệch):* Đăng ký mượn 1 Tua vít PH2 tại A2; nhưng lấy cả Tua vít PH2 và Kìm cắt tại A3; nhấn `HOÀN TẤT`.
  3. *Ca C (Không xác định):* Dùng tấm bìa che khuất 50% ống kính Camera 2; nhấn `HOÀN TẤT`.
* **Kết quả mong đợi:**
  - *Ca A:* Phân hệ AI trả về kết quả `KHỚP (MATCH)` (Confidence $\ge 0.90$); CSDL cập nhật trừ 1 Tua vít.
  - *Ca B:* Phân hệ AI trả về `SAI LỆCH (MISMATCH)` (Chỉ rõ ô A3 bị lấy thừa ngoài đăng ký); còi báo bip 3 tiếng.
  - *Ca C:* Phân hệ AI trả về `KHÔNG XÁC ĐỊNH (UNDETERMINED)`; hệ thống yêu cầu chụp lại.

---

### `TC-EXC-001` · Quy trình xử lý sai lệch theo Phương án A (1 lượt sửa & Dừng phiên)
* **Yêu cầu liên quan:** `[REQ-FR-008]`, `[GOAL-005]`
* **Tiền điều kiện:** Người dùng vừa hoàn tất thao tác nhưng AI phát hiện `SAI LỆCH` lần 1.
* **Các bước thực hiện:**
  1. Màn hình cảnh báo sai lệch hiển thị; người dùng chọn "Mở cửa sửa sai".
  2. Cửa mở ra; người dùng vẫn cố tình KHÔNG sửa lại vật tư, tiếp tục nhấn "HOÀN TẤT LẠI".
  3. Cửa đóng; Camera 2 chụp ảnh đối soát lần 2.
* **Kết quả mong đợi:**
  - AI tiếp tục kết luận `SAI LỆCH` lần 2.
  - Hệ thống **DỪNG PHIÊN LẬP TỨC**: Cửa giữ đóng 100%, tủ KHÔNG chuyển khay tiếp theo, KHÔNG tự quay về Home.
  - Bản ghi giao dịch chuyển sang trạng thái `PENDING_VERIFICATION`, lưu đính kèm 3 file ảnh (`pre`, `post_1`, `post_2`).
  - Màn hình hiển thị thông báo dừng phiên và yêu cầu liên hệ Quản đốc.

---

### `TC-EXC-002` · Quản đốc tra soát và giải tỏa giao dịch CHỜ XÁC MINH
* **Yêu cầu liên quan:** `[REQ-FR-009]`, `[GOAL-005]`
* **Tiền điều kiện:** Tủ đang bị khóa ở trạng thái `PENDING_VERIFICATION` từ ca thử `TC-EXC-001`.
* **Các bước thực hiện:**
  1. Quản đốc đăng nhập tài khoản vào cổng quản trị trên Kiosk.
  2. Mở mục [XÁC MINH SAI LỆCH], xem chuỗi 3 ảnh chụp bằng chứng đối chiếu.
  3. Chọn phương án giải quyết: "Chấp nhận ghi nhận mượn cả 2 dụng cụ" và nhấn "XÁC NHẬN GIẢI TỎA".
* **Kết quả mong đợi:**
  - CSDL cập nhật trừ cả 2 dụng cụ khỏi kho; trạng thái giao dịch chuyển từ `PENDING_VERIFICATION` sang `RESOLVED`.
  - Tủ được giải phóng khỏi trạng thái khóa, chuyển về `SYSTEM_READY` sẵn sàng phục vụ phiên mới.

---

### `TC-COMM-001` · Kiểm tra tính Idempotent của giao thức truyền thông Modbus TCP
* **Yêu cầu liên quan:** `[REQ-NFR-005]`
* **Tiền điều kiện:** Kết nối mạng Ethernet giữa Pi và PLC ổn định.
* **Các bước thực hiện:**
  1. Sử dụng script Python gửi gói tin Modbus TCP ghi lệnh `MoveTray(4)` với `REG_COMMAND_NONCE = 201`.
  2. Chờ servo bắt đầu di chuyển; lập tức gửi tiếp 3 lần gói tin y hệt với cùng `REG_COMMAND_NONCE = 201`.
  3. Quan sát phản ứng của PLC.
* **Kết quả mong đợi:**
  - PLC chỉ thực thi lệnh di chuyển khay số 4 đúng một lần duy nhất.
  - Ba gói tin lặp sau đó bị PLC bỏ qua (lọc theo nonce), không gây reset hay làm loạn chu trình chuyển động.
