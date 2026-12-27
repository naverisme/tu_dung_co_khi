# Kiến trúc Tổng thể Hệ thống & Quyền Sở hữu Dữ liệu (System Architecture)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `05-architecture` |
| **Phạm vi áp dụng** | Kiến trúc phân tầng phần cứng - phần mềm, ranh giới dữ liệu và xử lý lỗi |
| **Mã định danh liên quan** | `ARCH-SYS-001`, `MOD-001` đến `MOD-008` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Mục đích tài liệu

Tài liệu này xác định kiến trúc tổng thể của Tủ lưu trữ Vertical Carousel theo chuẩn ISO/IEC/IEEE 42010, phân chia rõ ràng trách nhiệm giữa tầng điều khiển thời gian thực (Real-time Controller - PLC) và tầng tính toán nhúng cấp cao (Edge Computing - Raspberry Pi), thiết lập nguyên tắc độc quyền dữ liệu (**Data Ownership**) và cơ chế cô lập sự cố.

---

## 2. Sơ đồ Kiến trúc Phân tầng Hệ thống (Container Diagram)

```mermaid
graph TD
    subgraph EDGE_COMPUTING["TẦNG MÁY TÍNH NHÚNG (Raspberry Pi 4 / Linux)"]
        direction TB
        UI["Ứng dụng Kiosk Web UI<br/>(React / Vue / HTML5)"]
        CORE_APP["Bộ điều phối Nghiệp vụ Kho<br/>(Python Service / FastAPI)"]
        AI_FACE["Phân hệ Nhận diện Mặt<br/>(OpenCV + InsightFace/FaceNet)"]
        AI_VISION["Phân hệ Kiểm đếm Lòng khay<br/>(YOLO / Feature Matching)"]
        DB[(Cơ sở dữ liệu SQLite<br/>tools_storage.db)]
        MODBUS_CLIENT["Trình điều khiển Modbus TCP Client<br/>(pymodbus)"]

        UI <--> CORE_APP
        CORE_APP <--> AI_FACE
        CORE_APP <--> AI_VISION
        CORE_APP <--> DB
        CORE_APP <--> MODBUS_CLIENT
    end

    subgraph REALTIME_CONTROL["TẦNG ĐIỀU KHIỂN CÔNG NGHIỆP (PLC Panasonic FP-X)"]
        direction TB
        MODBUS_SERVER["Modbus TCP Server / Module Mạng"]
        SAFETY_LOGIC["Bộ logic Giám sát An toàn & E-STOP"]
        MOTION_CTRL["Bộ điều khiển Chuyển động Servo A5 (FSM)"]
        DOOR_CTRL["Bộ điều khiển Cửa Vít me Stepper (FSM)"]

        MODBUS_SERVER <--> MOTION_CTRL
        MODBUS_SERVER <--> DOOR_CTRL
        SAFETY_LOGIC ===|"Khóa cứng liên động"| MOTION_CTRL
        SAFETY_LOGIC ===|"Khóa cứng liên động"| DOOR_CTRL
    end

    subgraph PHYSICAL_HARDWARE["TẦNG CƠ CẤU VẬT LÝ & CẢM BIẾN"]
        CAM1["Camera 1 (Face)"]
        CAM2["Camera 2 (Inventory)"]
        LED_BAR["Đèn LED Chiếu sáng"]
        SERVO_A5["Driver & Motor Servo Panasonic MINAS A5"]
        STEPPER["Driver & Động cơ bước trục vít me"]
        ESTOP_BTN["Nút E-STOP & Mành quang an toàn"]
        LIMIT_SW["Công tắc hành trình cửa (Mở/Đóng hết)"]
        HOME_SENS["Cảm biến tiệm cận Home & Định vị khay"]

        CAM1 -.->|"USB UVC"| AI_FACE
        CAM2 -.->|"USB/CSI"| AI_VISION
        CORE_APP -.->|"GPIO / Relay"| LED_BAR

        MODBUS_CLIENT ===|"Cáp mạng Ethernet (Modbus TCP)"| MODBUS_SERVER

        MOTION_CTRL ===|"Phát xung/hướng + BRK-OFF"| SERVO_A5
        DOOR_CTRL ===|"Xung/hướng"| STEPPER
        ESTOP_BTN ===|"Tiếp điểm cứng NC"| SAFETY_LOGIC
        LIMIT_SW ===|"Tín hiệu 24VDC"| DOOR_CTRL
        HOME_SENS ===|"Tín hiệu 24VDC"| MOTION_CTRL
    end
```

---

## 3. Nguyên tắc Phân chia Trách nhiệm & Quyền Sở hữu Dữ liệu (Data Ownership)

### 3.1. Phân định Biên giới PLC vs. Raspberry Pi
1. **PLC độc quyền sở hữu:**
   - Trạng thái an toàn tức thời của cơ cấu chuyển động (E-STOP, giới hạn hành trình, mành quang).
   - Tọa độ xung vị trí hiện tại của servo, trạng thái phanh giữ tải `BRK-OFF` và cờ toạ độ gốc Home.
   - Trạng thái công tắc hành trình cửa vít me.
   - **Nguyên tắc an toàn:** PLC có quyền đơn phương từ chối hoặc hủy bỏ mọi lệnh di chuyển từ Raspberry Pi nếu phát hiện điều kiện an toàn phần cứng bị vi phạm.
2. **Raspberry Pi độc quyền sở hữu:**
   - Cơ sở dữ liệu người dùng, phân quyền, mật khẩu/vector khuôn mặt.
   - Cơ sở dữ liệu danh mục vật tư, số lượng tồn kho định mức, vị trí hộc khay.
   - Dữ liệu ảnh gốc kiểm đếm (`IMG_PRE`, `IMG_POST`), kết quả suy luận AI.
   - Trạng thái phiên làm việc (`active_session`) và lịch sử giao dịch.
   - **Nguyên tắc toàn vẹn:** PLC không lưu trữ thông tin nghiệp vụ (ai mượn gì, giá trị vật tư bao nhiêu); PLC chỉ hiểu khái niệm *"Đưa khay số X đến vị trí cửa"*.

---

## 4. Cơ chế Cô lập Sự cố & Tự phục hồi (Fault Tolerance & Isolation)

| Sự cố phát sinh | Thành phần phát hiện | Cơ chế phản ứng tức thì | Trạng thái bảo toàn | Cơ chế khôi phục |
|---|---|---|---|---|
| **Mất kết nối mạng Ethernet PLC - Pi** | Cả hai phía (Heartbeat timeout 500ms) | Pi khóa màn hình báo lỗi mạng; PLC hủy bỏ các lệnh đang chờ, giữ nguyên trạng thái phanh đóng | Bản ghi phiên trên Pi lưu cờ `NETWORK_ERROR`; PLC giữ nguyên vị trí khay | Tự động kết nối lại (Auto-reconnect); Pi gửi truy vấn xác nhận vị trí khay hiện tại |
| **Nhấn nút Dừng khẩn cấp E-STOP** | Mạch an toàn phần cứng | Rơ le an toàn cắt nguồn động lực servo và stepper trong $\le 20\text{ ms}$; phanh từ servo đóng cứng | Khay dừng cơ học ngay lập tức; Pi nhận tín hiệu phụ, lưu snapshot phiên | Xoay nhả E-STOP $\rightarrow$ Nhấn nút Reset an toàn $\rightarrow$ Chạy quy trình tìm Home tốc độ chậm |
| **Phát hiện kẹp tay tại cửa vít me** | Mành quang an toàn | Mành quang ngắt tín hiệu về PLC; PLC đảo chiều động cơ bước mở rộng cửa ra $50\text{ mm}$ | Động cơ dừng, còi báo động kêu | Rút tay ra khỏi vùng cửa $\rightarrow$ Nhấn `HOÀN TẤT` để thử đóng lại |
| **Sai lệch vật tư sau 1 lượt sửa (Phương án A)** | Module AI trên Pi | Pi phát còi cảnh báo, gửi cờ khóa chuyển động xuống PLC; không gửi lệnh gọi khay tiếp theo | Cửa đóng an toàn, khay giữ nguyên vị trí, giao dịch lưu `CHỜ XÁC MINH` | Quản đốc đăng nhập cổng quản trị để đối soát ảnh và giải tỏa tủ |
| **Mất nguồn điện lưới đột ngột** | Bộ nguồn UPS / PLC P-FAIL | Phanh cơ khí servo tự động đóng khi mất điện áp cuộn hút (Fail-safe Spring-set Brake); Dynamic Brake hãm trôi | UPS cấp nguồn dự phòng cho PLC & Pi trong 5 phút để ghi dữ liệu xuống thẻ nhớ/SSD | Khởi động lại hệ thống $\rightarrow$ Chạy kiểm tra POST $\rightarrow$ Bắt buộc chạy chu trình Home |

---

## 5. Ma trận tham chiếu & Truy vết liên quan

| Thành phần kiến trúc | Module liên quan | Hợp đồng giao tiếp | Yêu cầu đáp ứng |
|:---:|---|---|---|
| Tầng Edge Computing | `MOD-APP`, `MOD-AUTH`, `MOD-VISION`, `MOD-DATA` | `[CTR-002]`, `[CTR-003]` | `[REQ-FR-001]`, `[REQ-FR-003]`, `[REQ-FR-007]` |
| Tầng Real-time Control | `MOD-PLC-MOTION`, `MOD-PLC-DOOR`, `MOD-PLC-SAFETY` | `[CTR-001]` | `[REQ-FR-004]`, `[REQ-FR-005]`, `[REQ-FR-010]` |
| Cơ chế liên động an toàn | `MOD-PLC-SAFETY` | `[CTR-001]` | `[REQ-NFR-002]`, `[REQ-NFR-004]` |
