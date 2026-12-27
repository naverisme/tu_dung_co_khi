# Phân rã Module & Ranh giới Trách nhiệm (Module Architecture)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `05-architecture` |
| **Phạm vi áp dụng** | Đặc tả 8 module thành phần, đầu vào/ra và hướng phụ thuộc |
| **Mã định danh liên quan** | `MOD-APP`, `MOD-AUTH`, `MOD-VISION`, `MOD-DATA`, `MOD-COMM`, `MOD-PLC-MOTION`, `MOD-PLC-DOOR`, `MOD-PLC-SAFETY` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Đồ thị Phụ thuộc Module (Dependency Graph - Cấm phụ thuộc vòng)

```mermaid
graph TD
    UI_VIEW["Giao diện Kiosk UI"] --> MOD_APP["MOD-APP: Điều phối Nghiệp vụ"]
    
    MOD_APP --> MOD_AUTH["MOD-AUTH: Xác thực Khuôn mặt"]
    MOD_APP --> MOD_VISION["MOD-VISION: Kiểm đếm Poka-Yoke"]
    MOD_APP --> MOD_DATA["MOD-DATA: Quản trị CSDL & Log"]
    MOD_APP --> MOD_COMM["MOD-COMM: Trình điều khiển Modbus TCP"]

    MOD_COMM ===|"Modbus TCP qua Cáp mạng"| MOD_PLC_COMM["PLC Network Interface"]
    
    MOD_PLC_COMM --> MOD_PLC_MOTION["MOD-PLC-MOTION: Điều khiển Servo A5"]
    MOD_PLC_COMM --> MOD_PLC_DOOR["MOD-PLC-DOOR: Điều khiển Cửa Vít me"]
    
    MOD_PLC_SAFETY["MOD-PLC-SAFETY: Giám sát An toàn & E-STOP"] -.->|"Khóa cưỡng bức"| MOD_PLC_MOTION
    MOD_PLC_SAFETY -.->|"Khóa cưỡng bức"| MOD_PLC_DOOR
```

*Ghi chú kiến trúc:* Hướng mũi tên là chiều phụ thuộc (Module A gọi Module B). Tuyệt đối không có mũi tên ngược chiều giữa các tầng, loại trừ 100% nguy cơ bế tắc chu trình (cyclic dependency deadlock).

---

## 2. Đặc tả Chi tiết từng Module

### 2.1. Nhóm Module trên Máy tính nhúng (Edge Computing Modules)

#### `MOD-APP` · Bộ điều phối Nghiệp vụ & Vòng đời Phiên (Session Orchestrator)
* **Trách nhiệm:** Quản lý máy trạng thái phiên làm việc (`active_session`), nhận thao tác từ UI, gọi module xác thực, lập kế hoạch tối ưu thứ tự khay, điều phối chu trình chụp ảnh trước/sau và kích hoạt xử lý ngoại lệ theo Phương án A.
* **Đầu vào:** Sự kiện cảm ứng từ người dùng, kết quả từ `MOD-AUTH` và `MOD-VISION`, phản hồi trạng thái từ `MOD-COMM`.
* **Đầu ra:** Lệnh gọi khay, lệnh đóng/mở cửa gửi tới `MOD-COMM`; giao diện cập nhật gửi tới Kiosk UI; lệnh ghi giao dịch gửi tới `MOD-DATA`.

#### `MOD-AUTH` · Phân hệ Xác thực Khuôn mặt Sinh trắc học (Face Biometrics)
* **Trách nhiệm:** Giao tiếp Camera 1, bắt khung hình mặt người, trích xuất vector embedding khuôn mặt, đối chiếu với danh sách mẫu để trả về `User_ID` và `Role`.
* **Đầu vào:** Luồng hình ảnh từ Camera 1 (`/dev/video0`), tập vector người dùng từ `MOD-DATA`.
* **Đầu ra:** `{ authenticated: bool, user_id: str, role: str, confidence: float }`.

#### `MOD-VISION` · Phân hệ Thị giác Kiểm đếm Lòng khay Poka-Yoke (Inventory Vision)
* **Trách nhiệm:** Điều khiển bật/tắt đèn LED buồng khay, kích hoạt Camera 2 chụp ảnh `IMG_PRE` và `IMG_POST`, so sánh sai khác tại các vùng hộc khay định hình, trả về số lượng biến động và trạng thái phân loại.
* **Đầu vào:** Tín hiệu chụp từ `MOD-APP`, ảnh từ Camera 2 (`/dev/video2`), cấu hình toạ độ hộc khay từ `MOD-DATA`.
* **Đầu ra:** `{ result: "MATCH" | "MISMATCH" | "UNDETERMINED", diff_items: [...], confidence: float }`.

#### `MOD-DATA` · Tầng Quản trị Cơ sở Dữ liệu & Lưu vết Kiểm toán (Data Access Layer)
* **Trách nhiệm:** Quản lý kết nối SQLite (`tools_storage.db`), thực thi các giao dịch ACID, quản lý bảng người dùng, vật tư, tồn kho, lịch sử mượn trả và log an ninh.
* **Đầu vào:** Các câu lệnh truy vấn/cập nhật từ `MOD-APP`.
* **Đầu ra:** Bộ kết quả dữ liệu (Dataset), trạng thái commit giao dịch.

#### `MOD-COMM` · Trình điều khiển Truyền thông Công nghiệp (Modbus TCP Client)
* **Trách nhiệm:** Đóng gói các lệnh điều khiển thành bản tin Modbus TCP, gán mã Nonce giao dịch duy nhất (`Transaction_ID`), đọc liên tục bảng thanh ghi trạng thái của PLC theo chu kỳ $50\text{ ms}$.
* **Đầu vào:** Lệnh mức cao từ `MOD-APP` (ví dụ: `MoveTray(3)`, `OpenDoor()`).
* **Đầu ra:** Các gói tin TCP socket gửi tới IP của PLC; trả về cờ trạng thái giải mã được cho `MOD-APP`.

---

### 2.2. Nhóm Module trên PLC Công nghiệp (PLC Control Modules)

#### `MOD-PLC-MOTION` · Bộ điều khiển Chuyển động Tủ xoay Servo A5 (Motion Controller)
* **Trách nhiệm:** Thực thi máy trạng thái điều khiển Servo: nhả phanh từ `BRK-OFF`, phát xung điều khiển servo theo profiler gia tốc, đọc tín hiệu `INP` và cảm biến định vị khay, đóng phanh giữ tải, báo hoàn tất.
* **Đầu vào:** Thanh ghi `Target_Tray_ID` từ `MOD-COMM`, tín hiệu `INP` từ Driver A5, cảm biến tiệm cận khay, cờ an toàn từ `MOD-PLC-SAFETY`.
* **Đầu ra:** Chuỗi xung điều khiển động cơ, tín hiệu rơ le điều khiển phanh từ, cờ trạng thái `TRAY_ARRIVED`.

#### `MOD-PLC-DOOR` · Bộ điều khiển Cửa Vít me Stepper (Door Controller)
* **Trách nhiệm:** Điều khiển động cơ bước quay trục vít me để đóng/mở cánh cửa buồng thao tác; đọc 2 công tắc hành trình mở hết / đóng hết; tích hợp ngắt khẩn cấp khi mành quang phát hiện vật cản.
* **Đầu vào:** Lệnh `DOOR_OPEN_CMD` / `DOOR_CLOSE_CMD` từ `MOD-COMM`, công tắc hành trình cửa, tín hiệu mành quang an toàn.
* **Đầu ra:** Xung điều khiển driver stepper, cờ trạng thái `DOOR_IS_OPEN`, `DOOR_IS_CLOSED`.

#### `MOD-PLC-SAFETY` · Bộ Giám sát An toàn Khẩn cấp & Khóa Liên động (Safety Supervisor)
* **Trách nhiệm:** Giám sát liên tục 24/7 mạch nút E-STOP, rơ le bảo vệ, quá nhiệt servo, cửa mở trong lúc servo chạy; can thiệp cắt cưỡng bức lệnh phát xung và đóng cứng phanh từ ngay khi có vi phạm.
* **Đầu vào:** Tiếp điểm nút E-STOP (NC), tín hiệu báo lỗi Alarm từ Driver A5, công tắc hành trình cửa.
* **Đầu ra:** Cờ cho phép chuyển động `MOTION_PERMITTED`, tín hiệu kích hoạt đèn tháp và còi báo động.

---

## 3. Ma trận tham chiếu & Truy vết liên quan

| Mã Module | Trụ cột chịu trách nhiệm | Hợp đồng giao tiếp | Yêu cầu đáp ứng |
|:---:|---|---|---|
| `MOD-APP` | `05-architecture` | `[CTR-002]`, `[CTR-003]` | `[REQ-FR-003]`, `[REQ-FR-008]` |
| `MOD-AUTH` | `05-architecture` | `[CTR-002]` | `[REQ-FR-001]` |
| `MOD-VISION` | `05-architecture` | `[CTR-003]` | `[REQ-FR-006]`, `[REQ-FR-007]` |
| `MOD-DATA` | `05-architecture` | N/A (Internal DB) | `[REQ-FR-002]`, `[REQ-FR-009]` |
| `MOD-COMM` | `05-architecture` | `[CTR-001]` | `[REQ-NFR-005]` |
| `MOD-PLC-MOTION` | `05-architecture` | `[CTR-001]` | `[REQ-FR-004]`, `[REQ-NFR-001]` |
| `MOD-PLC-DOOR` | `05-architecture` | `[CTR-001]` | `[REQ-FR-005]`, `[REQ-NFR-004]` |
| `MOD-PLC-SAFETY` | `05-architecture` | N/A (Hardwire Interlock) | `[REQ-FR-010]`, `[REQ-NFR-002]` |
