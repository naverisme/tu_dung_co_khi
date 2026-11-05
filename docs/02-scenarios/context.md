# Ngữ cảnh Hệ thống & Ranh giới Tác nhân (System Context)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `02-scenarios` |
| **Phạm vi áp dụng** | Toàn bộ biên giới tương tác ngoài của Tủ lưu trữ Vertical Carousel |
| **Mã định danh liên quan** | `CTX-001`, `ACT-001`, `ACT-002`, `ACT-003`, `ACT-004` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Mục đích tài liệu

Tài liệu này xác định ranh giới hệ thống (System Boundary) theo chuẩn C4 Context, liệt kê tất cả các tác nhân bên ngoài (con người, hệ thống ngoại vi, cảm biến và thiết bị chấp hành) có tương tác trực tiếp với Tủ lưu trữ Vertical Carousel, định rõ kênh giao tiếp và trách nhiệm tương hỗ.

---

## 2. Sơ đồ Ngữ cảnh Hệ thống (System Context Diagram)

```mermaid
graph TD
    subgraph SYSTEM["HỆ THỐNG TỦ LƯU TRỮ TỰ ĐỘNG VERTICAL CAROUSEL"]
        CORE["Bộ điều khiển Hợp nhất<br/>(Raspberry Pi 4 + PLC Công nghiệp)"]
    end

    %% Con người
    WORKER["Công nhân cơ khí / Thợ bảo trì<br/>[Tác nhân người dùng]"]
    SUPERVISOR["Quản đốc phân xưởng<br/>[Tác nhân quản trị]"]
    MAINT_ENG["Kỹ sư cơ điện / An toàn<br/>[Tác nhân kỹ thuật]"]

    %% Thiết bị ngoại vi
    CAM1["Camera 1 (Mặt trước)<br/>[Cảm biến thị giác khuôn mặt]"]
    CAM2["Camera 2 (Buồng khay)<br/>[Cảm biến kiểm đếm Poka-Yoke]"]
    SERVO_SYS["Hệ thống Servo A5 & Xích tải<br/>[Cơ cấu chấp hành chính]"]
    DOOR_SYS["Hệ thống Cửa Vít me Stepper<br/>[Cơ cấu chấp hành cửa]"]
    SAFETY_SENS["Mạch E-STOP & Mành quang<br/>[Thiết bị an toàn khẩn cấp]"]

    %% Luồng tương tác
    WORKER -->|"Mượn/Trả, Nhấn START/Hoàn tất"| CORE
    SUPERVISOR -->|"Quản trị nhân sự, Duyệt sai lệch"| CORE
    MAINT_ENG -->|"Căn chỉnh Home, Reset E-STOP"| CORE

    CORE -->|"Hiển thị hướng dẫn, Cảnh báo còi/đèn"| WORKER
    CORE -->|"Báo cáo đối soát CHỜ XÁC MINH"| SUPERVISOR

    CAM1 -.->|"Luồng video nhận diện mặt (USB/CSI)"| CORE
    CAM2 -.->|"Ảnh chụp lòng khay (USB/CSI)"| CORE
    CORE -->|"Bật/Tắt đèn LED buồng khay"| CAM2

    CORE ===|"Phát xung/hướng, Lệnh nhả phanh BRK"| SERVO_SYS
    SERVO_SYS ===|"Tín hiệu INP, Báo lỗi Alarm, Cảm biến Home"| CORE

    CORE ===|"Xung điều khiển Stepper, Chiều quay"| DOOR_SYS
    DOOR_SYS ===|"Công tắc hành trình mở/đóng hết"| CORE

    SAFETY_SENS ===|"Ngắt cứng nguồn Servo, Báo ngắt khẩn"| CORE
```

---

## 3. Danh mục Tác nhân Ngoại vi (External Actors)

| Mã tác nhân | Tên tác nhân | Loại tác nhân | Vai trò và Ranh giới giao tiếp |
|:---:|---|---|---|
| **`ACT-001`** | **Công nhân cơ khí** | Con người | Tương tác trực tiếp qua màn hình cảm ứng Kiosk, đối diện Camera 1 để nhận diện; nhận vật tư và trả vật tư qua cửa thao tác; nhấn nút vật lý `START` và nút mềm `HOÀN TẤT`. |
| **`ACT-002`** | **Quản đốc phân xưởng** | Con người | Thực hiện đăng ký người dùng mới, thu hồi quyền truy cập, xác nhận giải tỏa các giao dịch bị treo ở trạng thái `CHỜ XÁC MINH`. |
| **`ACT-003`** | **Kỹ sư bảo trì / An toàn** | Con người | Thao tác nút bấm dừng khẩn cấp `E-STOP`, xử lý sự cố kẹt xích, cân chỉnh độ võng xích tải, hiệu chuẩn cữ vị trí Home và kiểm tra driver servo. |
| **`ACT-004`** | **Phân hệ Ngoại vi Cơ điện tử** | Phần cứng | Bao gồm Driver Servo Panasonic MINAS A5, Động cơ bước cửa, Cảm biến tiệm cận quang, Công tắc hành trình cơ khí, Đèn tháp tín hiệu 3 màu, Còi báo công nghiệp. |
| **`ACT-005`** | **Phân hệ Thị giác Quang học** | Phần cứng | Bao gồm Camera 1 (Webcam HD), Camera 2 (Camera công nghiệp góc rộng), Đèn LED bar thanh chiếu sáng buồng thao tác. |

---

## 4. Ma trận tham chiếu & Truy vết liên quan

| Mã tác nhân | Use Case tương ứng | Yêu cầu liên quan |
|:---:|---|---|
| **`ACT-001`** | `[UC-002]`, `[UC-003]`, `[UC-004]` | `[REQ-FR-001]`, `[REQ-FR-003]`, `[REQ-FR-004]` |
| **`ACT-002`** | `[UC-005]`, `[UC-006]`, `[UC-007]` | `[REQ-FR-002]`, `[REQ-FR-008]`, `[REQ-FR-009]` |
| **`ACT-003`** | `[UC-001]`, `[UC-008]` | `[REQ-FR-005]`, `[REQ-NFR-002]` |
| **`ACT-004`** | `[UC-001]`, `[UC-003]`, `[UC-004]` | `[REQ-FR-004]`, `[REQ-FR-005]`, `[REQ-CTR-001]` |
| **`ACT-005`** | `[UC-002]`, `[UC-003]`, `[UC-004]` | `[REQ-FR-001]`, `[REQ-FR-006]`, `[REQ-FR-007]` |
