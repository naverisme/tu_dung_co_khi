# Danh mục Phiếu Giao việc Chi tiết (Task Packages)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `08-delivery` |
| **Phạm vi áp dụng** | 7 gói công việc độc lập cho các kỹ sư và AI coding agents |
| **Mã định danh liên quan** | `TASK-001` đến `TASK-007` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Nguyên tắc Thực thi Phiếu Giao việc

Mỗi phiếu giao việc (`TASK-xxx`) được thiết kế theo nguyên tử (atomic), xác định rõ ràng:
1. **Ranh giới File được phép sửa (Whitelist):** Lập trình viên hoặc AI Agent chỉ được phép tạo mới hoặc chỉnh sửa các file trong danh sách cho phép; tuyệt đối không can thiệp ra ngoài phạm vi.
2. **Ràng buộc phụ thuộc:** Điều kiện tiên quyết phải hoàn thành trước khi mở task.
3. **Bằng chứng bàn giao bắt buộc (Deliverables):** Phải có bằng chứng đo kiểm cụ thể (Unit test pass, test log, biên bản đo kiểm) mới được nghiệm thu đóng task.

---

## 2. Chi tiết 7 Gói Phiếu Giao việc (Task Packages)

### `TASK-001` · Xây dựng Pipeline Thị giác Kiểm đếm Lòng khay Poka-Yoke (`MOD-VISION`)
* **Người phụ trách:** Vũ (AI & Dữ liệu)
* **Yêu cầu & Hợp đồng liên quan:** `[REQ-FR-006]`, `[REQ-FR-007]`, `[REQ-NFR-003]`, `[CTR-003]`
* **Mục tiêu kỹ thuật:** Phát triển module chụp ảnh đồng bộ đèn LED, cắt trích xuất vùng hộc khay theo cấu hình ROI JSON, so sánh ảnh Pre/Post và phân loại 3 trạng thái: `KHỚP`, `SAI LỆCH`, `KHÔNG XÁC ĐỊNH`.
* **Ranh giới File ĐƯỢC PHÉP sửa (Whitelist):**
  - `src/vision/inventory_detector.py`
  - `src/vision/lighting_controller.py`
  - `config/compartment_rois.json`
  - `tests/test_inventory_detector.py`
* **Vùng File TUYỆT ĐỐI CẤM sửa:** `src/plc/*`, `src/auth/*`, `src/ui/*`, `src/database/*`.
* **Phụ thuộc tiền đề:** `TASK-007` (Giao tiếp cơ bản).
* **Bằng chứng bàn giao bắt buộc:** Bộ test `pytest tests/test_inventory_detector.py` pass 100%; Báo cáo benchmark phân loại trên tập 30 ảnh thử nghiệm đạt độ chính xác $\ge 98\%$.

---

### `TASK-002` · Xây dựng Bộ điều phối Kiosk UI, CSDL & Ngoại lệ Phương án A (`MOD-APP`, `MOD-DATA`)
* **Người phụ trách:** Vũ (Phần mềm)
* **Yêu cầu & Hợp đồng liên quan:** `[REQ-FR-002]`, `[REQ-FR-003]`, `[REQ-FR-008]`, `[REQ-FR-009]`, `[CTR-002]`, `[CTR-003]`, `[CTR-004]`
* **Mục tiêu kỹ thuật:** Lập trình máy trạng thái phiên mượn/trả trên Kiosk Web UI; kết nối CSDL SQLite (`tools_storage.db`); cài đặt logic xử lý sai lệch theo Phương án A (1 lượt sửa sai, dừng phiên, lưu `CHỜ XÁC MINH` kèm 3 ảnh).
* **Ranh giới File ĐƯỢC PHÉP sửa (Whitelist):**
  - `src/app/session_orchestrator.py`
  - `src/app/borrow_return_service.py`
  - `src/database/schema.sql`
  - `src/database/db_manager.py`
  - `src/ui/*` (HTML/CSS/JS Kiosk UI)
  - `tests/test_session_orchestrator.py`
* **Vùng File TUYỆT ĐỐI CẤM sửa:** `src/plc/*`, `src/vision/*`, `src/auth/*`.
* **Phụ thuộc tiền đề:** `TASK-001`, `TASK-003`, `TASK-006`.
* **Bằng chứng bàn giao bắt buộc:** Test case `TC-APP-001`, `TC-EXC-001`, `TC-EXC-002` chạy đạt Pass; demo kịch bản Phương án A tự động dừng tủ và khóa phiên chính xác.

---

### `TASK-003` · Xây dựng Module Nhận diện Mặt & Phân quyền Sinh trắc học (`MOD-AUTH`)
* **Người phụ trách:** Nghị (Thị giác & Nhận diện)
* **Yêu cầu & Hợp đồng liên quan:** `[REQ-FR-001]`, `[REQ-FR-002]`, `[CTR-002]`
* **Mục tiêu kỹ thuật:** Lập trình phân hệ nhận diện khuôn mặt qua Camera 1: trích xuất vector 512 chiều, đối soát mẫu, xử lý timeout 3.0s, cung cấp API xác thực và API đăng ký nhân viên mới cho Quản đốc.
* **Ranh giới File ĐƯỢC PHÉP sửa (Whitelist):**
  - `src/auth/face_recognizer.py`
  - `src/auth/face_enrollment.py`
  - `tests/test_face_recognizer.py`
* **Vùng File TUYỆT ĐỐI CẤM sửa:** `src/plc/*`, `src/vision/*`, `src/ui/*`.
* **Phụ thuộc tiền đề:** `MS-00`.
* **Bằng chứng bàn giao bắt buộc:** Test case `TC-AUTH-001` pass; thời gian xử lý đo được $\le 1.5\text{s}$; hàm kiểm tra timeout trả về `ERR_FACE_NOT_DETECTED` khi không có mặt.

---

### `TASK-004` · Lập trình FSM Điều khiển Chuyển động Servo A5 & Phanh trên PLC (`MOD-PLC-MOTION`)
* **Người phụ trách:** Tùng (Cơ điện & Điều khiển)
* **Yêu cầu & Hợp đồng liên quan:** `[REQ-FR-004]`, `[REQ-NFR-001]`, `[REQ-NFR-002]`, `[CTR-001]`
* **Mục tiêu kỹ thuật:** Lập trình khối hàm chuyển động trên PLC: điều khiển phát xung servo theo đường cong S-curve, xử lý trễ mở phanh `BRK-OFF` 100ms sau `Servo-ON`, đóng phanh hãm cứng rotor khi chạm cữ khay và nhận tín hiệu `INP`.
* **Ranh giới File ĐƯỢC PHÉP sửa (Whitelist):**
  - `plc/ladder/motion_control.fp` (hoặc định dạng project PLC tương ứng)
  - `plc/export/motion_fsm.st`
  - `tests/test_motion_fsm_sim.py`
* **Vùng File TUYỆT ĐỐI CẤM sửa:** `src/ui/*`, `src/auth/*`, `src/vision/*`.
* **Phụ thuộc tiền đề:** `TASK-007`.
* **Bằng chứng bàn giao bắt buộc:** Biên bản đo kiểm ca thử `TC-MOV-001` đạt sai số $\le \pm 2\text{ mm}$; biên bản thử nghiệm tải lệch tâm $15\text{ kg}$ mất nguồn đạt độ trôi $\le 10\text{ mm}$ (`TC-SAF-003`).

---

### `TASK-005` · Lập trình FSM Điều khiển Cửa Vít me Stepper & Mành quang trên PLC (`MOD-PLC-DOOR`)
* **Người phụ trách:** Tùng (Cơ điện & Điều khiển)
* **Yêu cầu & Hợp đồng liên quan:** `[REQ-FR-005]`, `[REQ-NFR-004]`, `[CTR-001]`
* **Mục tiêu kỹ thuật:** Lập trình chu trình đóng/mở cửa vít me tự động: giám sát 2 công tắc hành trình mở/đóng hết; lập trình ngắt khẩn cấp đảo chiều mở cửa trong $\le 50\text{ ms}$ khi mành quang bị ngắt tia; loại bỏ hoàn toàn logic tự đóng theo timer.
* **Ranh giới File ĐƯỢC PHÉP sửa (Whitelist):**
  - `plc/ladder/door_control.fp`
  - `plc/export/door_fsm.st`
* **Vùng File TUYỆT ĐỐI CẤM sửa:** `src/ui/*`, `src/vision/*`, `src/auth/*`.
* **Phụ thuộc tiền đề:** `TASK-007`.
* **Bằng chứng bàn giao bắt buộc:** Ca thử `TC-SAF-001` đạt Pass 100% trong cả 3 tình huống (Khóa quay khi cửa mở, Chống kẹp đảo chiều, Không tự đóng theo timer).

---

### `TASK-006` · Lập trình Bộ logic Giám sát An toàn Khẩn cấp & Homing trên PLC (`MOD-PLC-SAFETY`)
* **Người phụ trách:** Tùng (Cơ điện & Điều khiển)
* **Yêu cầu & Hợp đồng liên quan:** `[REQ-FR-010]`, `[REQ-NFR-002]`, `[CTR-001]`
* **Mục tiêu kỹ thuật:** Lập trình mạch logic giám sát E-STOP, rơ le nhiệt, liên động cửa-servo; xây dựng chu trình tìm Home an toàn 2 pha (kiểm tra cửa đóng $\rightarrow$ chạy JOG chậm tìm cảm biến Home và điểm Z-phase).
* **Ranh giới File ĐƯỢC PHÉP sửa (Whitelist):**
  - `plc/ladder/safety_interlock.fp`
  - `plc/ladder/homing_routine.fp`
* **Vùng File TUYỆT ĐỐI CẤM sửa:** `src/app/*`, `src/ui/*`.
* **Phụ thuộc tiền đề:** `TASK-004`, `TASK-005`.
* **Bằng chứng bàn giao bắt buộc:** Ca thử `TC-SAF-002` đạt Pass; E-STOP cắt nguồn động lực trong $\le 20\text{ ms}$; chu trình Home tái xác lập toạ độ chuẩn xác sau sự cố.

---

### `TASK-007` · Xây dựng Driver Modbus TCP & Cơ chế Khử trùng lặp Idempotency (`MOD-COMM`)
* **Người phụ trách:** Vũ (Phần mềm) + Tùng (PLC)
* **Yêu cầu & Hợp đồng liên quan:** `[REQ-NFR-005]`, `[CTR-001]`
* **Mục tiêu kỹ thuật:** Xây dựng driver giao tiếp Modbus TCP Client trên Python (Raspberry Pi) và Modbus Server trên PLC; cài đặt mã `REG_COMMAND_NONCE` để khử trùng lặp lệnh khi có độ trễ mạng.
* **Ranh giới File ĐƯỢC PHÉP sửa (Whitelist):**
  - `src/comm/modbus_driver.py`
  - `src/comm/plc_memory_map.py`
  - `plc/ladder/modbus_handler.fp`
  - `tests/test_modbus_idempotency.py`
* **Vùng File TUYỆT ĐỐI CẤM sửa:** `src/vision/*`, `src/auth/*`.
* **Phụ thuộc tiền đề:** `MS-00`.
* **Bằng chứng bàn giao bắt buộc:** Test case `TC-COMM-001` pass 100%; gửi 5 gói tin trùng lặp liên tiếp nhưng PLC chỉ thực thi đúng 1 lần.
