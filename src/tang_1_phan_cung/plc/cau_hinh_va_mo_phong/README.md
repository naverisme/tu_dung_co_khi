# Thành phần Con: Cấu hình Thanh ghi & Chế độ Mô phỏng PLC (`src/tang_1_phan_cung/plc/cau_hinh_va_mo_phong/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Cho phép đổi dòng PLC hoặc kiểm thử toàn bộ quy trình trên máy tính/Pi mà không phải sửa mã logic lõi.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_1_phan_cung/plc/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Tệp cấu hình ánh xạ thanh ghi (`../cau_hinh_plc.mau.json`) và cờ chọn backend (`REAL`/`SIM`).
- **Đầu ra:** Đối tượng transport đồng nhất (`InMemory` hoặc `PyModbus`) dùng chung cho mọi lệnh gọi phía trên.

## 3. Logic Cốt lõi (Sơ khai)
1. Tách rời hoàn toàn tên tín hiệu logic (`E_STOP_OK`, `DOOR_CLOSED_SW`) khỏi địa chỉ số thanh ghi (`DI/IR/COIL/HR`).
2. Kiểm tra tính hợp lệ của file cấu hình (không trùng địa chỉ, không thiếu tín hiệu an toàn) ngay lúc khởi động.
3. Hỗ trợ bơm lỗi giả lập (đứt cáp, kẹt cửa, chắn tia Z, nhiễu Readback) để kiểm thử an toàn.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["File cấu hình thanh ghi"] --> B["Kiểm tra trùng & thiếu"]
    B --> C["Chọn SIM hoặc REAL"]
    C --> D["Cung cấp transport thống nhất"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Cấu hình sai/trùng` | Hai tín hiệu cùng trỏ 1 địa chỉ hoặc thiếu trường an toàn | Từ chối khởi động ứng dụng thay vì chạy với ánh xạ sai |
| `Nhầm chế độ SIM` | Triển khai tủ thật nhưng quên tắt cờ mô phỏng | Buộc khóa cấu hình theo môi trường sản xuất và hiện cảnh báo đỏ |

## 6. Điểm Mở để Bạn Quyết định
- Dòng PLC thực tế bạn chọn (Mitsubishi, Siemens, Delta, LS, hay loại khác) dùng đánh số `0-indexed` hay `1-indexed`?
- Bạn muốn lưu cấu hình thanh ghi bằng JSON đơn giản hay YAML có chú thích?
- Có cần công cụ tự kiểm tra đọc thử toàn bộ bảng thanh ghi ngay khi cắm cáp lần đầu không?
