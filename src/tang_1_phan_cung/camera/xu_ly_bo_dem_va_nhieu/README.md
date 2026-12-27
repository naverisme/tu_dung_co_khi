# Thành phần Con: Xả Bộ đệm & Lọc Nhiễu Chụp Cụm (`src/tang_1_phan_cung/camera/xu_ly_bo_dem_va_nhieu/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Loại bỏ hoàn toàn khung hình cũ còn kẹt trong bộ đệm driver và giảm nhiễu cảm biến / rung cơ khí nhẹ ngay tại nguồn thu.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_1_phan_cung/camera/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Luồng khung hình thô từ camera, số khung cần xả (`flush_frames`) và kích thước cụm (`burst_count`).
- **Đầu ra:** Một khung hình sạch duy nhất đã lọc trung vị theo pixel (`Median`) đại diện cho trạng thái khay hiện tại.

## 3. Logic Cốt lõi (Sơ khai)
1. Xả bỏ các khung cũ trong ring-buffer ngay sau khi khay dừng và đèn LED đã sáng ổn định.
2. Chụp liên tiếp `N` khung hình rồi tính trung vị từng pixel để triệt nhiễu hạt ngẫu nhiên.
3. Cân bằng `N` sao cho đủ sạch nhưng không vượt quá ngân sách độ trễ trên Pi 4.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Khay dừng + LED sáng"] --> B["Xả N khung buffer cũ"]
    B --> C["Chụp cụm M khung liên tiếp"]
    C --> D["Gộp Median ra 1 ảnh sạch"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Rớt khung giữa cụm` | Driver không trả đủ số khung cần gộp trung vị | Thử thu lại cụm 1 lần; vẫn thiếu thì báo `E105` |
| `Lệch ảnh do rung` | Khay còn rung khiến các khung trong cụm lệch nhau | Tăng thời gian chờ tĩnh sau `TRAY_IN_POSITION` hoặc báo mờ |

## 6. Điểm Mở để Bạn Quyết định
- Số khung xả buffer (`flush_frames`) tối thiểu trên driver Linux V4L2 thực tế bạn muốn đặt là bao nhiêu?
- Với mỗi lần chụp `BEFORE`/`AFTER`, bạn chọn gộp `3` hay `5` khung hình (đánh đổi giữa sạch nhiễu và thời gian)?
- Có giữ tùy chọn chụp nhanh 1 khung cho chế độ xem trực tiếp (Live Preview) của kỹ sư không?
