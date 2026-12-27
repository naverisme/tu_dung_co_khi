# Thành phần Con: Giám sát Nhiệt độ Pi 4 & Nguồn UPS (`src/tang_1_phan_cung/cam_bien/giam_sat_nhiet_va_ups/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Phát hiện sớm quá nhiệt gây giảm xung (throttling) và xử lý tắt máy sạch khi mất điện lưới để bảo vệ thẻ nhớ và CSDL SQLite.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_1_phan_cung/cam_bien/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Cảm biến nhiệt SoC/tủ và chân tín hiệu `AC_FAIL` / `BATTERY_LOW` từ bộ lưu điện UPS.
- **Đầu ra:** Chỉ số sức khỏe môi trường và sự kiện ưu tiên cao (`THERMAL_WARN`, `UPS_POWER_FAIL`).

## 3. Logic Cốt lõi (Sơ khai)
1. Đọc nhiệt độ định kỳ; phát cảnh báo sớm trước khi chạm ngưỡng giảm xung CPU của Pi 4.
2. Chống nhiễu chân UPS (debounce) để không tắt nhầm khi điện lưới chập chờn thoáng qua.
3. Khi xác nhận pin yếu: ngừng nhận phiên mới, xả WAL SQLite và tắt hệ thống an toàn.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Đọc nhiệt + GPIO UPS"] --> B["Lọc nhiễu debounce"]
    B --> C["So ngưỡng cảnh báo"]
    C --> D["Cảnh báo HMI hoặc tắt sạch"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Quá nhiệt SoC` | Quạt tản nhiệt hỏng hoặc tủ kín bị nóng | Báo vàng/đỏ lên màn hình kỹ sư, hạn chế tác vụ nền nặng |
| `Mất điện đột ngột` | UPS báo pin sắp cạn giữa ca làm việc | Khóa mở cửa mới, checkpoint DB (`E409` nếu còn phiên mở) |

## 6. Điểm Mở để Bạn Quyết định
- Bạn sẽ trang bị loại UPS nào (HAT pin trên Pi 4 hay UPS 24V công nghiệp cấp chung PLC)?
- Ngưỡng nhiệt cảnh báo vàng/đỏ bạn chọn (`75°C / 82°C` hay chặt hơn tùy điều kiện xưởng)?
- Khi mất điện lưới, hệ thống giữ máy chạy tối đa bao nhiêu phút trước khi tự tắt an toàn?
