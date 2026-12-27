# Thành phần Con: Logic Bắt tay, Watchdog & Readback PLC (`src/tang_1_phan_cung/plc/logic_bat_tay_va_watchdog/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Bảo đảm mỗi lệnh cơ khí gửi xuống PLC đều theo thứ tự, được xác nhận đúng mã lệnh, kiểm tra ngược giá trị đã ghi và tự ngắt an toàn khi treo.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_1_phan_cung/plc/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Lệnh điều khiển khay/cửa/quyền xoay từ Tầng 2 và tín hiệu `DI/IR` đọc về từ PLC.
- **Đầu ra:** Báo cáo trạng thái xác nhận (`readback_verified`, `watchdog_ok`, `ack_code`) và cờ khóa xoay an toàn.

## 3. Logic Cốt lõi (Sơ khai)
1. Duy trì 1 luồng sở hữu socket duy nhất kèm hàng đợi lệnh để tránh đua gói tin Modbus.
2. Mỗi lệnh gắn `nonce`/`CMD_SEQ` tăng đơn điệu; chỉ tính thành công khi đọc ngược (`Readback`) khớp 100%.
3. Watchdog phát nhịp đều; nếu mất nhịp hoặc timeout → tự động đưa hệ thống về trạng thái khóa an toàn.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Lệnh + CMD_SEQ"] --> B["Ghi thanh ghi PLC"]
    B --> C["Đọc ngược Readback"]
    C --> D["Chốt ACK hoặc khóa E207"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Mất nhịp Watchdog` | PLC hoặc Pi phản hồi quá thời gian cho phép | Chặn xoay ngay (`E205`), chuyển trạng thái chờ nối lại giãn dần |
| `Sai lệch Readback` | Giá trị đọc lại khác giá trị vừa ghi do nhiễu đường truyền | Không bật cờ hoàn tất (`E207`), giữ nguyên khóa cơ khí |

## 6. Điểm Mở để Bạn Quyết định
- Chu kỳ nhịp tim Watchdog (ví dụ `200 ms` / timeout `600 ms`) bạn chọn mức nào phù hợp với PLC thật?
- Số lần thử lại khi rớt gói Modbus tạm thời trước khi báo `E205` là bao nhiêu?
- Khi PLC tự phục hồi sau mất kết nối, hệ thống bắt buộc xác nhận tay hay tự về trạng thái sẵn sàng?
