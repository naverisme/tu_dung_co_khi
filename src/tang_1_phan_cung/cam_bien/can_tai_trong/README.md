# Thành phần Con: Cảm biến Cân Tải trọng (LoadCell) (`src/tang_1_phan_cung/cam_bien/can_tai_trong/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Cung cấp số đo khối lượng ổn định để suy ra số lượng linh kiện nhỏ dạng xá (ốc, vít, phớt, chíp) mà camera khó đếm chính xác.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_1_phan_cung/cam_bien/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Tín hiệu ADC từ bộ đọc cân (`NAU7802`/`HX711`/Modbus), giá trị `tare` và `unit_weight_g`.
- **Đầu ra:** Bản ghi `LoadCellReading` gồm `delta_weight_g`, `noise_sigma_g` và cờ độ ổn định tín hiệu.

## 3. Logic Cốt lõi (Sơ khai)
1. Chờ khay dừng tĩnh rồi thu chuỗi mẫu liên tiếp và lọc trung vị để khử rung cơ khí.
2. Chỉ cho phép chốt số khi độ lệch chuẩn nằm dưới ngưỡng ổn định; tín hiệu lơ lửng phải báo không chắc chắn.
3. Hỗ trợ hiệu chỉnh điểm không (`Zero/Tare`) và phát hiện trôi nền theo thời gian.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Đọc chuỗi mẫu ADC"] --> B["Lọc rung Median & trừ Tare"]
    B --> C["Kiểm độ lệch chuẩn ổn định"]
    C --> D["Xuất LoadCellReading"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Cân chưa ổn định` | Khay còn rung hoặc tay người chạm hốc khi chốt số | Trả cờ chưa ổn định (`E105`), không tự làm tròn số lượng |
| `Mất tín hiệu / quá tải` | Đứt dây LoadCell hoặc vượt tải trọng tối đa | Khóa hốc `BULK_BIN`, phát lỗi `E203` chờ bảo trì |

## 6. Điểm Mở để Bạn Quyết định
- Bạn chọn chip đọc cân `NAU7802` (I2C ổn định), `HX711`, hay đầu cân công nghiệp đọc qua Modbus?
- Dải tải trọng và sai số tối thiểu (ví dụ linh kiện nhẹ nhất nặng bao nhiêu gram)?
- Chu kỳ yêu cầu hiệu chỉnh lại điểm không (`Tare`) định kỳ sẽ là bao lâu?
