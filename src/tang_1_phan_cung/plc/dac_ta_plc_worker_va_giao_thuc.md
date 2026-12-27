# Đặc tả con: `PlcWorker` & Giao thức Bắt tay Modbus (`plc/`)

> Tài liệu trung gian mức phát triển (Low-Level Design) để cài đặt trực tiếp vào [`src/tang_1_phan_cung/plc/`](README.md) mà không cần phỏng đoán hành vi.

---

## 1. Giao diện Chuẩn (`PlcTransport` & `PlcWorker`)

```python
from concurrent.futures import Future
from dataclasses import dataclass
from typing import Protocol

@dataclass(frozen=True)
class PlcSnapshot:
    monotonic_s: float
    online: bool
    thru_beam_z_clear: bool      # DI 0
    e_stop_ok: bool              # DI 1 (NC: 1 = binh thuong)
    light_curtain_ok: bool       # DI 2
    door_closed_sw: bool         # DI 3
    door_open_sw: bool           # DI 4
    tray_in_position: bool       # DI 5
    motor_busy: bool             # DI 6
    plc_ready: bool              # DI 7
    current_tray_no: int         # IR 0
    plc_state_code: int          # IR 1
    plc_fault_code: int          # IR 2
    ack_cmd_seq: int             # IR 3
    ack_result_code: int         # IR 4
    plc_heartbeat: int           # IR 5

class PlcTransport(Protocol):
    def read_discrete_inputs_block(self, start: int, count: int) -> list[bool]: ...
    def read_input_registers_block(self, start: int, count: int) -> list[int]: ...
    def write_coil(self, addr: int, val: bool) -> None: ...
    def read_coil(self, addr: int) -> bool: ...
    def write_register(self, addr: int, val: int) -> None: ...
    def read_register(self, addr: int) -> int: ...
    def close(self) -> None: ...
```

## 2. Bảng Mã Lệnh (`CMD_OPCODE`) & Mã Kết quả (`ACK_RESULT_CODE`)

| `CMD_OPCODE` (HR4) | Tên lệnh | Tham số đi kèm | Timeout chờ `COMPLETED` |
| :---: | :--- | :--- | :---: |
| `0` | `NOP` | Không | — |
| `1` | `MOVE_TRAY` | `HR0 = target_tray_no (1..24)` | `15.0 s` |
| `2` | `OPEN_DOOR` | Không (`HR0 = current`) | `5.0 s` |
| `3` | `CLOSE_DOOR` | Yêu cầu `COIL2 = 1` | `5.0 s` |
| `4` | `LOCK_ALL_SAFE` | Cắt quyền xoay `COIL3 = 0` | `1.0 s` |
| `5` | `RESET_SOFT_FAULT` | Chỉ sau khi hết lỗi cứng | `2.0 s` |

| `ACK_RESULT_CODE` (IR4) | Ý nghĩa | Xử lý tại `PlcWorker` |
| :---: | :--- | :--- |
| `0` | `NONE` | Đang chờ PLC nhận |
| `1` | `ACCEPTED` | Giữ `Future` chờ `COMPLETED` |
| `2` | `COMPLETED` | Hoàn tất lệnh thành công |
| `3` | `REJECTED_SAFETY` | Hoàn tất với lỗi `E201/E202/E206` |
| `4` | `REJECTED_BUSY` | Trả lỗi `E401`, không gửi lặp tự động |
| `5` | `REJECTED_INVALID_ARG` | Trả lỗi `E207`, ghi log `ERROR` |

## 3. Vòng lặp `PlcWorker` (1 Socket Owner Thread)

```text
Mỗi chu kỳ 50 ms:
  1. Nếu mất kết nối:
       - Chờ backoff (0.5 -> 1.0 -> 2.0 -> 5.0 s) rồi connect()
       - Ghi log ĐÚNG 1 LẦN khi chuyển ONLINE <-> OFFLINE
  2. Mỗi >= 200 ms: đảo bit pi_hb ^= 1, ghi HR3 = pi_hb
  3. Đọc gộp ĐÚNG 2 lệnh: DI(0, 8) + IR(0, 6)  (mục tiêu < 5 ms trên Ethernet)
  4. Watchdog chiều ngược:
       - Nếu IR5 (PLC_HEARTBEAT) không đổi quá 600 ms -> online=False, lỗi E205
  5. EdgeDetector: so sánh Snapshot mới vs cũ -> CHỈ phát sự kiện & ghi log khi đổi cạnh:
       - DOOR_CLOSED_SW: 0->1 -> phát DOOR_CLOSED_SAFE (nếu DI0==1)
       - E_STOP_OK: 1->0      -> phát ESTOP_TRIPPED (ưu tiên cao nhất)
       - LIGHT_CURTAIN_OK: 1->0 -> phát CURTAIN_BLOCKED
  6. Lấy tối đa 1 lệnh từ command_queue (FIFO):
       - Ghi HR0 (nếu MOVE_TRAY), ghi HR4 (opcode)
       - Readback HR0 & HR4; lệch -> hủy lệnh, trả E207
       - Tăng cmd_seq = (cmd_seq + 1) & 0xFFFF or 1
       - Ghi HR5 = cmd_seq (luôn ghi CUỐI CÙNG)
       - Chờ IR3 == cmd_seq và IR4 in (2,3,4,5) trước deadline
```

## 4. Đặc tả Bơm lỗi cho `SimPlcTransport` (6 kịch bản chuẩn)
1. `drop_connection`: ném `OSError` tại mọi hàm đọc/ghi để test fail-closed & tự nối lại.
2. `freeze_plc_heartbeat`: ngừng đảo bit `IR5` quá `600 ms` để test phát hiện PLC treo.
3. `trip_estop_mid_move`: đảo `DI1 = 0` khi đang ở trạng thái `MOVING_TRAY`.
4. `block_thru_beam_z`: đặt `DI0 = 0` ngay khi cửa vừa đóng `DI3 = 1`.
5. `corrupt_readback_hr`: cộng sai `+1` khi đọc ngược `HR1/HR2/HR4/HR5`.
6. `door_jam_timeout`: giữ `DI6 = 1` quá `5.0 s` sau khi gửi `OPEN_DOOR`/`CLOSE_DOOR`.

## 5. Ma trận Kiểm thử Nghiệm thu (`TC-PLC-*`)
| Mã TC | Kịch bản kiểm thử | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-PLC-01` | Gửi `MOVE_TRAY(5)` bình thường | `Readback` khớp, `HR5` ghi cuối, chờ `IR3==seq` & `IR4==2` |
| `TC-PLC-02` | `freeze_plc_heartbeat` `> 600 ms` | `online=False`, báo `E205`, từ chối lệnh mới |
| `TC-PLC-03` | `corrupt_readback_hr` trên `HR1` | `COIL1` giữ `False`, trả `E207` |
| `TC-PLC-04` | `block_thru_beam_z` khi đóng cửa | `authorized_rotation=False`, mã lỗi `104` |
| `TC-PLC-05` | `trip_estop_mid_move` | Phát sự kiện `ESTOP_TRIPPED` ngay chu kỳ `50 ms` tiếp theo |
| `TC-PLC-06` | `drop_connection` rồi khôi phục sau `3s` | Fail-closed suốt `3s`, tự nối lại backoff không rò socket |
| `TC-PLC-07` | Gọi `publish_decision` từ 4 luồng đồng thời | Tất cả đi qua `CommandQueue`, `0` xung đột socket |
| `TC-PLC-08` | Chạy `10 phút` liên tục ở nhịp `200 ms` | Log không ghi lặp heartbeat (bảo vệ thẻ SD) |
