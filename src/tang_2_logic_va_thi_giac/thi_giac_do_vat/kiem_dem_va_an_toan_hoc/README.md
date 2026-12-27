# Thành phần Con: Kiểm đếm Hốc, Tràn viền & Dị vật (`src/tang_2_logic_va_thi_giac/thi_giac_do_vat/kiem_dem_va_an_toan_hoc/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Xác định chính xác trạng thái từng hốc (`OCCUPIED`/`VACANT`/`REVIEW`) đồng thời chặn lỗi đặt kênh tràn viền và dị vật rơi trên khay trước khi xoay.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_2_logic_va_thi_giac/thi_giac_do_vat/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Ảnh khay đã nắn phẳng, nền chuẩn `CIE Lab`, mặt nạ `core`/`ring` từng hốc và ngưỡng thực nghiệm.
- **Đầu ra:** Kết quả kiểm định từng hốc, danh sách hốc tràn viền (`HAZARD`) và diện tích/vị trí dị vật (`FOD`).

## 3. Logic Cốt lõi (Sơ khai)
1. Bù sáng nhẹ theo vùng nền ổn định và áp dụng ngưỡng khác biệt thích nghi theo nhiễu nền.
2. Lọc bóng đổ mềm và ánh lóa kim loại trước khi kết luận; dùng 3 vùng trễ để tránh nhấp nháy ranh giới.
3. Ưu tiên tuyệt đối cảnh báo an toàn cơ khí (`HAZARD`, `FOD`) lên trên mọi kết quả khác.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Ảnh phẳng + nền chuẩn"] --> B["Bù sáng & lọc bóng/lóa"]
    B --> C["Đo core/ring từng hốc + FOD"]
    C --> D["Trạng thái hốc & cờ an toàn"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Đặt kênh / tràn viền` | Vật vượt biên hốc ra vùng cấm xung quanh (`E104`) | Khóa xoay PLC ngay, trả tọa độ hốc để tô vòng đỏ |
| `Nằm vùng không chắc` | Độ che phủ rơi vào khoảng giữa rỗng và đầy (`E105`) | Đánh dấu `REVIEW_REQUIRED`, không tự đoán liều |

## 6. Điểm Mở để Bạn Quyết định
- Kích thước dị vật (`FOD`) nhỏ nhất bạn muốn bắt buộc phát hiện là bao nhiêu `mm²`?
- Khoảng hở tối thiểu giữa 2 hốc liền kề trên thiết kế khay xốp CNC thực tế của bạn là bao nhiêu `mm`?
- Khi gặp hốc rơi vào vùng trễ không chắc chắn, cho chụp lại tự động hay dừng ngay chờ kiểm tra?
