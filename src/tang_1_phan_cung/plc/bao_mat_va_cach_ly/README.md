# Thành phần Con: Bảo mật & Cách ly Mạng PLC (`src/tang_1_phan_cung/plc/bao_mat_va_cach_ly/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Ngăn chặn truy cập trái phép hoặc ghi chồng lệnh vào PLC vì giao thức Modbus truyền thống không có mã hóa hay xác thực.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_1_phan_cung/plc/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Địa chỉ IP nguồn, cấu hình cổng mạng riêng (`Ethernet 1-1` / `RS-485`) và yêu cầu ghi thanh ghi.
- **Đầu ra:** Kênh kết nối đã kiểm chứng nguồn hợp lệ và danh sách vùng nhớ được phép đọc/ghi.

## 3. Logic Cốt lõi (Sơ khai)
1. Áp dụng nguyên tắc đơn người ghi: Pi chỉ ghi vùng lệnh/kiểm định, PLC chỉ ghi vùng cảm biến/trạng thái.
2. Chỉ cho phép 1 tiến trình duy nhất trên Pi mở kết nối tới PLC qua IP tĩnh hoặc cổng serial chỉ định.
3. Không bao giờ cầu nối (bridge) mạng PLC trực tiếp ra Wi-Fi/Internet nhà xưởng.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Yêu cầu mở kết nối PLC"] --> B["Kiểm IP / cổng serial"]
    B --> C["Khóa quyền đơn người ghi"]
    C --> D["Cấp phiên kết nối cô lập"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Sai nguồn kết nối` | Cố kết nối PLC từ dải IP lạ hoặc cấu hình sai cổng | Từ chối mở socket, ghi cảnh báo `E303` vào log an ninh |
| `Ghi ngoài vùng phép` | Lệnh cố ghi vào địa chỉ thanh ghi thuộc quyền PLC | Chặn ngay ở lớp driver trước khi gửi gói tin |

## 6. Điểm Mở để Bạn Quyết định
- Bạn sẽ dùng kết nối Ethernet TCP tĩnh 1-1 hay RS-485 cách ly quang cho tủ thực tế?
- Có sử dụng tường lửa cục bộ (`nftables`/`ufw`) để khóa cứng cổng 502 chỉ tới IP của PLC không?
- Nếu cần chẩn đoán PLC từ xa, bạn chọn VPN riêng hay bắt buộc cắm cáp trực tiếp tại tủ?
