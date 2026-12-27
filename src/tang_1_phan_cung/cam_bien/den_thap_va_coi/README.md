# Thành phần Con: Điều khiển Đèn tháp & Còi Báo (`src/tang_1_phan_cung/cam_bien/den_thap_va_coi/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Phản hồi trực quan bằng ánh sáng và âm thanh ở khoảng cách xa trong xưởng ồn để công nhân và quản đốc nhận biết ngay trạng thái tủ.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_1_phan_cung/cam_bien/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Trạng thái vận hành tủ (`IDLE`, `PASS`, `DOOR_TIMEOUT`, `SELF_FIX`, `HAZARD`, `ESTOP`, `MAINTENANCE`).
- **Đầu ra:** Tín hiệu bật/tắt/nháy 3 kênh đèn (`XANH`, `VÀNG`, `ĐỎ`) và còi bíp theo mẫu nhịp riêng.

## 3. Logic Cốt lõi (Sơ khai)
1. Ánh xạ xác định 1-1 từ trạng thái máy sang kiểu hiển thị đèn/còi (không để logic rải rác khắp giao diện).
2. Cho phép ngắt tiếng còi nhắc tạm thời nhưng giữ đèn cảnh báo tới khi hết lỗi.
3. Chế độ an toàn: khi lỗi nghiêm trọng hoặc mất heartbeat, ưu tiên đèn đỏ cố định.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Sự kiện trạng thái FSM"] --> B["Tra bảng đèn / nhịp còi"]
    B --> C["Xuất GPIO hoặc coil PLC"]
    C --> D["Phản hồi trực quan tại tủ"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Lỗi xuất tín hiệu` | Relay/GPIO kẹt hoặc mất phản hồi PLC | Ghi log bảo trì và vẫn hiển thị cảnh báo đỏ trên màn hình HMI |
| `Xung đột lệnh đèn` | Hai luồng gửi trạng thái đèn trái ngược nhau | Ưu tiên theo thang mức độ an toàn cao nhất (`ESTOP > HAZARD > WARN > PASS`) |

## 6. Điểm Mở để Bạn Quyết định
- Đèn tháp và còi sẽ đấu trực tiếp vào PLC hay điều khiển qua mạch relay của Raspberry Pi?
- Bạn muốn quy ước cụ thể nhịp còi và màu đèn cho từng trạng thái (chờ, quá giờ, lỗi, bảo trì)?
- Có cần khung giờ ca đêm tự giảm âm lượng hoặc chỉ chớp đèn không?
