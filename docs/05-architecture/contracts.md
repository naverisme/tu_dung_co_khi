# Hợp đồng Giao tiếp & Bản đồ Bộ nhớ Modbus (Contracts & Memory Map)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `05-architecture` |
| **Phạm vi áp dụng** | Giao thức truyền thông Modbus TCP giữa Pi - PLC, API nội bộ và bảng mã lỗi |
| **Mã định danh liên quan** | `CTR-001` (Modbus Map), `CTR-002` (Face API), `CTR-003` (Vision API), `CTR-004` (Error Codes) |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Hợp đồng Truyền thông Modbus TCP PLC - Raspberry Pi (`CTR-001`)

*Giao thức:* Modbus TCP qua cổng chuẩn `502`. Raspberry Pi đóng vai trò **Modbus Client (Master)**; PLC đóng vai trò **Modbus Server (Slave)** với địa chỉ mặc định `192.168.1.10`.

### 1.1. Bảng Trạng thái Đầu vào Rời rạc (Discrete Inputs - Read Only: Function Code 02)
Địa chỉ quy ước base-0 (tương ứng vùng địa chỉ 10001+ trong chuẩn Modbus):

| Địa chỉ Bit | Tên tín hiệu PLC | Kiểu | Ý nghĩa logic khi giá trị = 1 |
|:---:|---|:---:|---|
| `0x0000` | `DI_ESTOP_OK` | BOOL | Mạch dừng khẩn cấp E-STOP thông suốt (1 = Bình thường, 0 = Bị nhấn/Hở) |
| `0x0001` | `DI_SERVO_READY` | BOOL | Driver Panasonic A5 sẵn sàng nhận lệnh điều khiển |
| `0x0002` | `DI_SERVO_INP` | BOOL | Tín hiệu In-Position từ Driver A5: rotor đã nằm trong dải dung sai vị trí |
| `0x0003` | `DI_SERVO_ALARM` | BOOL | Driver A5 báo lỗi (Quá dòng, quá tải, lệch pha, kẹt cơ khí) |
| `0x0004` | `DI_DOOR_FULLY_OPENED` | BOOL | Công tắc hành trình MỞ HẾT cửa vít me đang chạm cữ |
| `0x0005` | `DI_DOOR_FULLY_CLOSED` | BOOL | Công tắc hành trình ĐÓNG HẾT cửa vít me đang chạm cữ |
| `0x0006` | `DI_LIGHT_CURTAIN_OK` | BOOL | Mành quang an toàn thông suốt (1 = An toàn, 0 = Phát hiện tay/vật cản) |
| `0x0007` | `DI_TRAY_ALIGNED` | BOOL | Cảm biến tiệm cận quang xác nhận khay đã vào đúng cữ cửa thao tác |
| `0x0008` | `DI_HOMING_DONE` | BOOL | Hệ thống đã xác lập toạ độ gốc Home thành công |
| `0x0009` | `DI_MOTION_ACTIVE` | BOOL | Cơ cấu carousel đang trong quá trình xoay chuyển động |

### 1.2. Bảng Cuộn hút Lệnh Điều khiển (Coils - Read/Write: Function Code 01, 05, 15)
Địa chỉ quy ước base-0 (vùng địa chỉ 00001+):

| Địa chỉ Bit | Tên lệnh điều khiển | Kiểu | Ý nghĩa tác động khi ghi giá trị = 1 |
|:---:|---|:---:|---|
| `0x0000` | `DO_CMD_START_HOMING` | BOOL | Kích hoạt chu trình tìm Home an toàn |
| `0x0001` | `DO_CMD_MOVE_TRAY` | BOOL | Kích hoạt lệnh xoay đưa khay đến vị trí chỉ định |
| `0x0002` | `DO_CMD_OPEN_DOOR` | BOOL | Kích hoạt động cơ bước mở cửa buồng thao tác |
| `0x0003` | `DO_CMD_CLOSE_DOOR` | BOOL | Kích hoạt động cơ bước đóng cửa buồng thao tác |
| `0x0004` | `DO_CMD_RESET_ALARM` | BOOL | Xóa cờ lỗi và reset driver servo sau sự cố |
| `0x0005` | `DO_CMD_BUZZER_BEEP` | BOOL | Bật còi báo bip 1 tiếng (dùng cho cảnh báo âm thanh) |
| `0x0006` | `DO_CMD_LOCK_CAROUSEL`| BOOL | Khóa cưỡng bức servo (dùng cho Phương án A khi có sai lệch) |

### 1.3. Bảng Thanh ghi Trạng thái (Input Registers - Read Only: Function Code 04)
Địa chỉ quy ước base-0 (vùng địa chỉ 30001+):

| Địa chỉ Reg | Tên thanh ghi | Kiểu dữ liệu | Ý nghĩa |
|:---:|---|:---:|---|
| `0x0000` | `REG_CURRENT_TRAY_ID` | INT16 | Số hiệu khay cơ khí đang ở vị trí cửa (1 - 16, 0 = Chưa xác định) |
| `0x0001` | `REG_SERVO_ERR_CODE` | UINT16 | Mã lỗi trả về từ Driver Panasonic A5 (ví dụ: Err 14, Err 16) |
| `0x0002` | `REG_PLC_STATE_MACHINE`| UINT16 | Trạng thái FSM của PLC (0=Init, 1=Ready, 2=Moving, 3=DoorOpen, 4=Fault) |
| `0x0003` | `REG_HEARTBEAT_ECHO` | UINT16 | Giá trị phản hồi lại giá trị Heartbeat mà Pi vừa ghi xuống |

### 1.4. Bảng Thanh ghi Tham số Lệnh (Holding Registers - Read/Write: Function Code 03, 06, 16)
Địa chỉ quy ước base-0 (vùng địa chỉ 40001+):

| Địa chỉ Reg | Tên thanh ghi | Kiểu dữ liệu | Ý nghĩa |
|:---:|---|:---:|---|
| `0x0000` | `REG_TARGET_TRAY_ID` | INT16 | Số hiệu khay mục tiêu cần đưa đến cửa (1 - 16) |
| `0x0001` | `REG_COMMAND_NONCE` | UINT16 | **Mã Nonce giao dịch duy nhất** (Tránh gửi trùng lặp lệnh - Idempotency) |
| `0x0002` | `REG_HEARTBEAT_SEND` | UINT16 | Bộ đếm thời gian thực tăng dần từ Pi để PLC giám sát mất kết nối |

---

## 2. Hợp đồng API Phân hệ Nhận diện Mặt (`CTR-002`)

*Giao thức:* REST over HTTP / JSON nội bộ trên localhost (`http://127.0.0.1:8001/api/face`).

```json
// POST /api/face/recognize
// Request:
{
  "timeout_sec": 3.0,
  "threshold": 0.85
}

// Response Thành công:
{
  "status": "SUCCESS",
  "matched": true,
  "user_id": "usr_9b1deb4d3b7d48",
  "employee_code": "NV-102",
  "full_name": "Nguyễn Văn A",
  "role": "WORKER",
  "confidence": 0.94
}

// Response Không thấy mặt:
{
  "status": "TIMEOUT",
  "matched": false,
  "error_code": "ERR_FACE_NOT_DETECTED"
}
```

---

## 3. Hợp đồng API Phân hệ Kiểm đếm Thị giác Lòng khay (`CTR-003`)

*Giao thức:* REST over HTTP / JSON nội bộ (`http://127.0.0.1:8002/api/vision`).

```json
// POST /api/vision/inspect
// Request:
{
  "session_id": "ses_20261105_001",
  "tray_id": 3,
  "expected_changes": [
    { "compartment_code": "A2", "item_code": "TL-SCREW-PH2", "action": "REMOVE", "qty": 1 }
  ],
  "capture_type": "POST_OPERATION"
}

// Response Khớp hoàn toàn:
{
  "status": "COMPLETED",
  "classification": "MATCH",
  "confidence": 0.96,
  "image_path": "/data/images/ses_20261105_001_tray_3_post.jpg",
  "discrepancies": []
}

// Response Phát hiện Sai lệch:
{
  "status": "COMPLETED",
  "classification": "MISMATCH",
  "confidence": 0.91,
  "image_path": "/data/images/ses_20261105_001_tray_3_post.jpg",
  "discrepancies": [
    {
      "compartment_code": "A3",
      "expected_state": "PRESENT",
      "detected_state": "EMPTY",
      "suspected_item": "TL-PLIER-CUT"
    }
  ]
}
```

---

## 4. Danh mục Mã Lỗi Kỹ thuật Chuẩn (`CTR-004`)

| Mã lỗi hệ thống | Tên lỗi | Nguyên nhân kích hoạt | Cơ chế xử lý bắt buộc |
|---|---|---|---|
| `ERR_PLC_COMM_TIMEOUT` | Mất liên lạc Modbus TCP | Quá $500\text{ ms}$ không nhận được phản hồi từ PLC | Khóa giao diện Kiosk, chuyển đèn tháp sang Đỏ |
| `ERR_SERVO_FAULT` | Sự cố Driver Servo A5 | Tín hiệu `DI_SERVO_ALARM = 1` | Cắt xung điều khiển, đóng phanh từ, hiển thị mã lỗi Driver |
| `ERR_DOOR_OBSTACLE` | Vướng vật cản cửa vít me | Mành quang ngắt khi cửa đang đóng | Dừng động cơ bước ngay lập tức, đảo chiều mở cửa |
| `ERR_HOMING_FAILED` | Thất bại tìm gốc Home | Quá $30\text{s}$ không chạm cảm biến Home | Dừng JOG, còi cảnh báo, yêu cầu kỹ sư cơ điện kiểm tra |
| `ERR_MISMATCH_EXCEEDED`| Sai lệch quá lượt sửa | Lần kiểm đếm thứ 2 vẫn `MISMATCH` | **Kích hoạt Phương án A:** Dừng phiên, khóa tủ, lưu `CHỜ XÁC MINH` |
| `ERR_VISION_UNDETERMINED`| Ảnh không đạt chất lượng | Thiếu sáng, mờ nét hoặc AI tin cậy $< 0.70$ | Thử chụp lại 2 lần với hiệu chỉnh đèn LED |
