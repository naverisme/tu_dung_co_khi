# Tầng 1 — Giao tiếp Truyền thông & Khóa liên động PLC

- **Sơ đồ chi tiết (.drawio):** [plc_layer_architecture.drawio](../00_kien_truc_tong_the/so_do/plc_layer_architecture.drawio)
- **Mã tham chiếu hiện có:** [`src/tang_1_phan_cung/plc/plc_bridge.py`](../../src/tang_1_phan_cung/plc/plc_bridge.py) · mẫu cấu hình [`cau_hinh_plc.mau.json`](../../src/tang_1_phan_cung/plc/cau_hinh_plc.mau.json)

---

## 1. Bảo mật & An toàn (Security)

1. **Lý thuyết cốt lõi — "Cách ly & Hạn chế":** Giao thức PLC truyền thống (Modbus TCP/RTU) **không có mã hóa hay xác thực tích hợp**. Bảo mật dựa vào cách ly mạng vật lý (cáp Ethernet riêng nối thẳng Pi 4 ↔ PLC hoặc RS-485 độc lập), tách khỏi Internet/Wi-Fi văn phòng, và tường lửa chỉ mở đúng cổng quy định (`TCP 502`).
2. **Nguyên tắc Đơn người ghi (Single-Writer Principle):** Chấm dứt hoàn toàn xung đột ghi đè thanh ghi:
   - **PLC chỉ ghi** `DI (FC02)` và `IR (FC04)` → **Pi 4 chỉ ĐỌC**.
   - **Pi 4 chỉ ghi** `Coil (FC05)` và `HR (FC06)` → **PLC chỉ ĐỌC**.
3. **Kiểm tra toàn vẹn (Write-then-Readback):** Ghi đủ dữ liệu lệnh và quyền xoay xong, bắt buộc đọc ngược lại xác nhận khớp 100% rồi mới kích cờ `VISION_INSPECTION_DONE` hoặc tăng `CMD_SEQ`.
4. **Ranh giới An toàn Cứng (Hardware Safety):** Raspberry Pi 4 (Linux + Python) **không phải** Safety PLC. `E-Stop`, rèm quang (`Light Curtain`), công tắc hành trình cửa, tia quang trục Z (`Thru-Beam`) và quá tải biến tần phải đấu thẳng vào PLC/Safety Relay:
   $$\text{MOTOR\_RUN} = \text{E\_STOP\_OK} \land \text{LIGHT\_CURTAIN\_OK} \land \text{DOOR\_CLOSED\_SW} \land \text{THRU\_BEAM\_Z\_CLEAR} \land \text{PI\_WATCHDOG\_OK} \land \text{VISION\_ALLOW\_ROTATION}$$

---

## 2. Bản đồ Thanh ghi Modbus (0-indexed)

### A. PLC → Pi 4 (Pi chỉ ĐỌC — Đọc gộp 2 lệnh mỗi `50 ms`)

| Loại | Địa chỉ | Tên tín hiệu | Ý nghĩa |
| :--- | :---: | :--- | :--- |
| **DI (FC02)** | `0` | `THRU_BEAM_Z_CLEAR` | `1` = tia quang trần khay thông; `0` = vật nhô vượt trần |
| **DI (FC02)** | `1` | `E_STOP_OK` | `1` = bình thường (tiếp điểm NC); `0` = nhấn dừng khẩn |
| **DI (FC02)** | `2` | `LIGHT_CURTAIN_OK` | `1` = vùng cửa an toàn; `0` = có người/vật cản |
| **DI (FC02)** | `3` | `DOOR_CLOSED_SW` | `1` = cửa vitme đã đóng kín |
| **DI (FC02)** | `4` | `DOOR_OPEN_SW` | `1` = cửa mở hết hành trình |
| **DI (FC02)** | `5` | `TRAY_IN_POSITION` | `1` = khay đã dừng đúng encoder |
| **DI (FC02)** | `6` | `MOTOR_BUSY` | `1` = motor đang chuyển động |
| **DI (FC02)** | `7` | `PLC_READY` | `1` = chế độ `AUTO`, đã Home, không lỗi cứng |
| **IR (FC04)** | `0` | `CURRENT_TRAY_NO` | Số khay hiện tại (`1..24`; `0` = chưa Home) |
| **IR (FC04)** | `1` | `PLC_STATE_CODE` | `0=IDLE`, `1=HOMING`, `2=MOVING`, `3=OPENING`, `4=OPEN`, `5=CLOSING`, `6=WAIT_VISION`, `99=FAULT` |
| **IR (FC04)** | `2` | `PLC_FAULT_CODE` | `0=OK`, `201=ESTOP`, `202=CURTAIN`, `203=JAM`, `204=OVERLOAD`, `205=PI_WDG`, `206=THRU_BEAM` |
| **IR (FC04)** | `3` | `ACK_CMD_SEQ` | PLC chép lại đúng `CMD_SEQ` sau khi nhận/hoàn tất lệnh |
| **IR (FC04)** | `4` | `ACK_RESULT_CODE` | `0=NONE`, `1=ACCEPTED`, `2=COMPLETED`, `3=REJ_SAFETY`, `4=REJ_BUSY`, `5=REJ_ARG` |
| **IR (FC04)** | `5` | `PLC_HEARTBEAT` | PLC đảo bit `0 ↔ 1` mỗi `200 ms` |

### B. Pi 4 → PLC (Pi GHI & Readback — PLC chỉ ĐỌC)

| Loại | Địa chỉ | Tên tín hiệu | Ý nghĩa |
| :--- | :---: | :--- | :--- |
| **COIL (FC05)** | `1` | `VISION_INSPECTION_DONE` | Chỉ bật sau khi Readback khớp cả 4 giá trị kiểm định |
| **COIL (FC05)** | `2` | `VISION_ALLOW_DOOR_CLOSE` | `1` = cho phép đóng cửa |
| **COIL (FC05)** | `3` | `VISION_ALLOW_ROTATION` | `1` = cho phép xoay trục chính |
| **COIL (FC05)** | `4` | `LED_INSPECTION_ON` | Bật/tắt đèn buồng chụp đồng bộ |
| **HR (FC06)** | `0` | `TARGET_TRAY_NO` | Khay mục tiêu (`1..24`) |
| **HR (FC06)** | `1` | `VISION_ERROR_CODE` | `0=PASS`, `103=SPOOF/SWAP/LEDGER`, `104=HAZARD/FOD/BEAM`, `105=CALIB/REVIEW` |
| **HR (FC06)** | `2` | `INSPECTION_NONCE` | Số tăng đơn điệu `1..65535` (không dùng `0`) |
| **HR (FC06)** | `3` | `PI_HEARTBEAT` | Pi đảo bit `0 ↔ 1` mỗi `200 ms` (timeout PLC: `600 ms`) |
| **HR (FC06)** | `4` | `CMD_OPCODE` | `0=NOP`, `1=MOVE_TRAY`, `2=OPEN_DOOR`, `3=CLOSE_DOOR`, `4=LOCK_ALL_SAFE`, `5=RESET_SOFT_FAULT` |
| **HR (FC06)** | `5` | `CMD_SEQ` | **Ghi cuối cùng** sau khi Readback `HR0`, `HR4` khớp |

---

## 3. Logic Truyền thông & Luồng Bắt tay

```mermaid
sequenceDiagram
    participant FSM as "Session FSM (Pi 4)"
    participant W as "PlcWorker Thread"
    participant PLC as "PLC Controller"

    loop "Moi 200ms - Bidirectional Watchdog"
        W->>PLC: "Ghi HR3 PI_HEARTBEAT (0/1)"
        W->>PLC: "Doc gop DI 0..7 va IR 0..5"
    end

    FSM->>W: "move_tray(5)"
    W->>PLC: "Ghi HR0=5, HR4=MOVE_TRAY -> Readback OK -> Ghi HR5 CMD_SEQ=11"
    PLC-->>W: "IR3 ACK_CMD_SEQ=11, IR4=ACCEPTED"
    PLC-->>W: "DI5 TRAY_IN_POSITION=1, IR0=5, IR4=COMPLETED"
    W-->>FSM: "Event TRAY_ARRIVED(5)"

    Note over FSM,PLC: "Chup BEFORE -> OPEN_DOOR -> Dong cua + Z-Beam -> Chup AFTER -> Vision"

    FSM->>W: "publish_decision(PASS/FAIL)"
    W->>PLC: "Ghi HR2=NONCE, HR1=ERR, COIL2, COIL3"
    W->>PLC: "Readback kiem chung ca 4 dia chi"
    W->>PLC: "Ghi COIL1 VISION_INSPECTION_DONE=1"
```

**5 quy tắc triển khai bắt buộc:**
1. **1 Socket Owner Thread duy nhất** (`pymodbus` không thread-safe; API/FSM gửi lệnh qua `Queue`).
2. **Đọc gộp trọn khối** (`DI 0..7`, `IR 0..5` trong 2 gói tin `< 5 ms`).
3. **Fail-Closed & Reconnect giãn dần** (`0.5s → 1s → 2s → 5s`). Khi mất link hoặc `PLC_HEARTBEAT` đứng im `> 600 ms`, chặn phiên mới ngay.
4. **Chỉ ghi log khi chuyển trạng thái** (không log từng nhịp `200 ms` để bảo vệ thẻ nhớ SD).
5. **Chế độ giả lập đầy đủ (`SimPlcTransport`)** dùng chung interface `PlcTransport` và hỗ trợ bơm lỗi trước khi đấu nối PLC thật.

---

## 4. Lựa chọn Giao thức & Cấu hình

| Lựa chọn | Khi nào dùng | Lưu ý kỹ thuật |
| :--- | :--- | :--- |
| **Modbus TCP** *(Ưu tiên 1)* | PLC có cổng Ethernet | Nối thẳng 1-1 (`eth0` IP tĩnh), tách hẳn khỏi LAN văn phòng |
| **Modbus RTU (RS-485)** *(Ưu tiên 2)* | PLC cũ chỉ có Serial | Dùng USB-to-RS485 **cách ly quang**, dây xoắn chống nhiễu biến tần |
| **GPIO trực tiếp 3.3V** *(Tránh)* | Không khuyến nghị | Dễ nhiễu/hỏng Pi khi đóng cắt rơ-le, biến tần |
| **File cấu hình ngoài** | Bắt buộc | Tách IP, port, baudrate, timeout, bảng địa chỉ ra `config/plc_map.json` |
