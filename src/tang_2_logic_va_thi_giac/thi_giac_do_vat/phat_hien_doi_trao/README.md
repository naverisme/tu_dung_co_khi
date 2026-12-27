# Thành phần Con: Phát hiện Đổi tráo trên Hốc tĩnh (`src/tang_2_logic_va_thi_giac/thi_giac_do_vat/phat_hien_doi_trao/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Ngăn chặn hành vi rút dụng cụ tốt và đặt vật tương tự thế chỗ vào những hốc không khai báo thay đổi trong cùng một lượt mở cửa.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_2_logic_va_thi_giac/thi_giac_do_vat/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Cặp ảnh `BEFORE` và `AFTER` đã nắn phẳng cùng danh sách hốc không khai báo đổi trạng thái.
- **Đầu ra:** Báo cáo khác biệt trực tiếp (`StaticPocketDiff`) liệt kê các hốc nghi bị đổi tráo ngầm.

## 3. Logic Cốt lõi (Sơ khai)
1. Chỉ so sánh trực tiếp `BEFORE` với `AFTER` trên các hốc đang có đồ (`≠ VACANT`) để giảm nhiễu.
2. Tính tỷ lệ điểm ảnh đổi màu/cạnh vượt ngưỡng cục bộ bên trong vùng lõi hốc.
3. Kết hợp kiểm tra lại độ lệch biên sáng tổng thể để tránh báo động giả khi đèn dao động nhẹ.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Cặp ảnh BEFORE / AFTER"] --> B["Lọc các hốc tĩnh đang có đồ"]
    B --> C["So lệch màu & cạnh cục bộ"]
    C --> D["Cảnh báo đổi tráo E103"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Báo động đổi tráo` | Tỷ lệ điểm đổi trên hốc tĩnh vượt ngưỡng cho phép | Gắn cờ `UNDECLARED_SWAP_DETECTED`, khóa phiếu chờ quản đốc |
| `Bóng/lóa lệch giữa 2 ảnh` | Ánh sáng nền trôi quá lớn giữa `BEFORE` và `AFTER` | Hạ sang `REVIEW_REQUIRED` (`E105`) thay vì quy kết gian lận nhầm |

## 6. Điểm Mở để Bạn Quyết định
- Với các dụng cụ bóng loáng (crôm/inox), bạn muốn dung sai tỷ lệ đổi điểm ảnh nới hơn dụng cụ sơn mờ không?
- Nếu công nhân lỡ xoay nhẹ vị trí 1 cờ lê trong cùng hốc mà không lấy đi, mức nào coi là chấp nhận được?
- Bạn có muốn tự động chạy thêm lớp kiểm tra vật liệu trên hốc nghi đổi tráo trước khi khóa phiếu?
