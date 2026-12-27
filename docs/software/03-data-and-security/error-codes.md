# Bảng Mã lỗi Thống nhất (`E100–E599`)

Mọi phân hệ (`PLC`, `Vision`, `Identity`, `FSM`, `Storage`, `HMI`) **phải dùng chung 1 dải mã lỗi chuẩn hóa** này để giao diện, PLC và nhật ký kiểm toán nói cùng một ngôn ngữ.

| Dải mã | Phân hệ | Mã cụ thể | Ý nghĩa | Hành động hệ thống |
| :---: | :--- | :---: | :--- | :--- |
| **E1xx** | Vision & Đối soát | `E103` | `PRE_OPEN_DISCREPANCY` / `UNDECLARED_SWAP_DETECTED` / `MATERIAL_SPOOF_SUSPECTED` | Ghi phiếu sai lệch, khóa ảnh `INCIDENT_180D`, chờ Supervisor |
| **E1xx** | Vision & Đối soát | `E104` | `MECHANICAL_HAZARD` / `FOD_DETECTED` | **Khóa xoay PLC (`0`)**; cho phép tự sửa `≤ 2` lượt |
| **E1xx** | Vision & Đối soát | `E105` | `REVIEW_REQUIRED` (ảnh mờ, mất AprilTag, chưa hiệu chỉnh, cân lơ lửng) | Chạy `Retry-Once`; vẫn lỗi thì **khóa xoay PLC (`0`)** |
| **E2xx** | PLC & Phần cứng | `E201` | `E_STOP_ACTIVE` | PLC cắt motor cứng; FSM đóng băng chờ reset vật lý |
| **E2xx** | PLC & Phần cứng | `E202` | `LIGHT_CURTAIN_BLOCKED` | PLC dừng cửa/trục xoay ngay lập tức |
| **E2xx** | PLC & Phần cứng | `E203` | `DOOR_JAM_OR_SENSOR_FAULT` | Khóa khay, phát còi/đèn đỏ, gọi bảo trì |
| **E2xx** | PLC & Phần cứng | `E204` | `MOTOR_OVERLOAD` | PLC cắt động cơ bảo vệ biến tần |
| **E2xx** | PLC & Phần cứng | `E205` | `PLC_LINK_DOWN` / `WATCHDOG_TIMEOUT` | Fail-closed, `/health/ready=503`, tự nối lại giãn dần |
| **E2xx** | PLC & Phần cứng | `E206` | `THRU_BEAM_Z_BLOCKED` | PLC chặn xoay cứng, yêu cầu hạ vật nhô cao |
| **E2xx** | PLC & Phần cứng | `E207` | `READBACK_MISMATCH` | Không bật cờ hoàn tất / không tăng `CMD_SEQ` |
| **E3xx** | Bảo mật & RBAC | `E301` | `AUTH_FAILED_OR_LOCKED` | Sai PIN/mật khẩu; khóa tạm 5 phút sau 5 lần sai |
| **E3xx** | Bảo mật & RBAC | `E302` | `REAUTH_REQUIRED` | Thiếu `reauth_token` còn hạn (60s) cho thao tác nguy hiểm |
| **E3xx** | Bảo mật & RBAC | `E303` | `LOCAL_ONLY_VIOLATION` | Chặn tuyệt đối lệnh mở cửa/xoay khay gọi từ mạng LAN |
| **E3xx** | Bảo mật & RBAC | `E304` | `SELF_APPROVAL_DENIED` | Chặn Supervisor tự giải tỏa lỗi của chính mình (`403`) |
| **E4xx** | Quy trình FSM | `E401` | `CABINET_BUSY` | Vi phạm `Single-Flight Lock` (`active_sessions` đã có người) |
| **E4xx** | Quy trình FSM | `E402` | `DOOR_TIMEOUT` | Mở cửa quá `120s`, bật đèn vàng & còi nhắc |
| **E4xx** | Quy trình FSM | `E409` | `POWER_LOSS_MID_SESSION` | Khóa khay ngay khi `BOOT_RECOVERY`, chờ Supervisor kiểm kê |
| **E5xx** | Lưu trữ & Ops | `E501` | `DISK_SPACE_CRITICAL` | `/health/ready=503`, chặn phiên mới, chạy dọn ảnh `PASS_30D` |
| **E5xx** | Lưu trữ & Ops | `E502` | `CHECKSUM_MISMATCH` | Ảnh/Profile/Chuỗi `audit_logs` bị hỏng hoặc can thiệp |
| **E5xx** | Lưu trữ & Ops | `E503` | `RTC_TIME_INVALID` | Chặn mở phiên cho tới khi giờ hệ thống hợp lệ |
