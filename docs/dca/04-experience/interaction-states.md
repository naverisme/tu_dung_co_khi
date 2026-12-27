# Trạng thái Tương tác & Phản hồi Hệ thống (Interaction States)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `04-experience` |
| **Phạm vi áp dụng** | Đặc tả hành vi phản hồi, máy trạng thái tương tác và xử lý ngoại lệ |
| **Mã định danh liên quan** | `STATE-001` đến `STATE-008` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Máy Trạng thái Tương tác Toàn hệ thống (Interaction State Machine)

```mermaid
stateDiagram-v2
    [*] --> SYS_INIT: Cấp nguồn
    SYS_INIT --> SYS_READY: POST kiểm tra an toàn OK + Home OK
    SYS_INIT --> HARDWARE_FAULT: Lỗi servo / E-STOP hở

    state SYS_READY {
        [*] --> IDLE_WAITING
        IDLE_WAITING --> FACE_SCANNING: Chạm Bắt đầu
        FACE_SCANNING --> IDLE_WAITING: Hết 3s không thấy mặt
        FACE_SCANNING --> SESSION_ACTIVE: Xác thực khớp
    }

    state SESSION_ACTIVE {
        [*] --> SELECTING_ITEMS
        SELECTING_ITEMS --> TRAY_MOVING: Xác nhận gọi khay
        
        state TRAY_MOVING {
            [*] --> CAROUSEL_ROTATING: Đèn Vàng chớp
            CAROUSEL_ROTATING --> POSITION_LOCKED: INP + Cảm biến khay
            POSITION_LOCKED --> PRE_CAPTURING: Bật LED buồng khay
            PRE_CAPTURING --> DOOR_OPENING: Chụp ảnh Pre xong
            DOOR_OPENING --> WAITING_USER_ACTION: Cửa mở hết
        }

        WAITING_USER_ACTION --> DOOR_CLOSING: Nhấn HOÀN TẤT
        DOOR_CLOSING --> POST_INSPECTING: Cửa đóng hết
        DOOR_CLOSING --> DOOR_OPENING: Mành quang vướng vật cản!

        state POST_INSPECTING {
            [*] --> RUNNING_AI: So khớp Pre vs Post
            RUNNING_AI --> MATCH_CONFIRMED: Kết quả KHỚP
            RUNNING_AI --> MISMATCH_DETECTED: Kết quả SAI LỆCH
            RUNNING_AI --> UNDETERMINED_RETRY: Kết quả KHÔNG XÁC ĐỊNH
        }

        MISMATCH_DETECTED --> RETRY_OPERATION: Mở cửa sửa sai lần 1
        RETRY_OPERATION --> POST_INSPECTING: Nhấn HOÀN TẤT LẠI

        MATCH_CONFIRMED --> TRAY_MOVING: Còn khay tiếp theo
        MATCH_CONFIRMED --> SESSION_SUCCESS: Hết danh sách khay
    }

    MISMATCH_DETECTED --> INCIDENT_SUSPENDED: Vẫn SAI LỆCH lần 2 (Phương án A)
    INCIDENT_SUSPENDED --> SYS_READY: Quản đốc duyệt giải tỏa
    SESSION_SUCCESS --> SYS_READY: Tự động đăng xuất sau 5s

    state EMERGENCY_STOPPED {
        [*] --> POWER_CUT: Ngắt điện động lực tức thì
        POWER_CUT --> FAULT_LATCHED: Còi báo liên tục
    }

    SESSION_ACTIVE --> EMERGENCY_STOPPED: Nhấn nút E-STOP!
    SYS_READY --> EMERGENCY_STOPPED: Nhấn nút E-STOP!
    EMERGENCY_STOPPED --> SYS_INIT: Reset E-STOP + Nhấn START
```

---

## 2. Bảng Đặc tả Phản hồi tại từng Trạng thái (Feedback Matrix)

| Trạng thái tương tác | Màn hình Kiosk hiển thị | Đèn tháp tín hiệu | Còi báo âm thanh | Cơ cấu cơ khí & Cửa | Hành vi cho phép người dùng |
|---|---|---|---|---|---|
| **`IDLE_WAITING`** | Màn hình chờ, nút "Bắt đầu xác thực" | **Xanh** sáng | Tắt | Cửa đóng 100%, Servo giữ phanh | Chạm nút bắt đầu xác thực |
| **`FACE_SCANNING`** | Khung video Camera 1, đếm lùi 3s | **Xanh** sáng | Bip ngắn 1 tiếng | Cửa đóng, Servo khóa | Nhìn thẳng vào Camera 1 |
| **`TRAY_MOVING`** | Animation khay đang xoay: *"Đang đưa khay #X đến cửa..."* | **Vàng** nhấp nháy | Bip ngắt quãng | Cửa đóng 100%, Servo A5 quay | Không cho phép can thiệp cơ khí |
| **`WAITING_USER`** | Thông tin vật tư cần lấy/trả, nút `HOÀN TẤT` nổi bật | **Xanh** sáng | Tắt (Bip nhắc nếu $> 60\text{s}$) | Cửa mở hết, ngắt xung servo | Thao tác lấy/đặt vật tư trong khay |
| **`DOOR_CLOSING`** | Thông báo: *"Cửa đang đóng - Vui lòng tránh vùng nguy hiểm"* | **Vàng** nhấp nháy | Tắt | Stepper kéo đóng cửa, mành quang quét | Tránh xa buồng cửa |
| **`POST_INSPECT`** | Spinner: *"Đang kiểm đếm Poka-Yoke..."* | **Vàng** nhấp nháy | Tắt | Cửa đóng 100%, LED buồng sáng | Chờ kết quả AI trong 2s |
| **`MISMATCH_L1`** | Bảng cảnh báo đỏ: Hiển thị vật tư lệch, nút "Mở cửa sửa sai" | **Vàng + Đỏ** | Bip 3 tiếng ngắn | Cửa chuẩn bị mở lại | Kiểm tra lại vật tư trong khay |
| **`INCIDENT_HOLD`**| Màn hình khóa: *"Phiên bị tạm dừng - Chờ Quản đốc đối soát"* | **Đỏ** nhấp nháy | Bip dài 3 tiếng | Cửa đóng 100%, Tủ dừng an toàn | Đóng phiên, báo Quản đốc |
| **`EMERGENCY_STOP`**| Màn hình đỏ rực: *"DỪNG KHẨN CẤP - NGUỒN ĐỘNG LỰC ĐÃ NGẮT"* | **Đỏ** sáng liên tục | Còi hú liên tục | Ngắt nguồn Servo & Cửa, Phanh từ đóng | Rời xa thiết bị, kiểm tra kẹt |
