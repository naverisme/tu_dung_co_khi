# Thành phần Con: Tồn kho, Quá hạn & Báo cáo (`SCR-SUP-03/04`) (`src/tang_4_giao_dien/giam_sat_quan_doc/ton_kho_va_bao_cao/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Cho phép Quản đốc nắm tức thời trạng thái toàn bộ tủ, phát hiện dụng cụ mượn quá hạn và xuất dữ liệu kiểm toán phục vụ báo cáo xưởng.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_4_giao_dien/giam_sat_quan_doc/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Bộ lọc theo khay/nhóm đồ/thời gian/nhân viên và lệnh xuất CSV/PDF (chỉ đọc).
- **Đầu ra:** Bảng tồn kho trực quan, cảnh báo quá hạn và tệp báo cáo có ghi vết người xuất vào `audit_logs`.

## 3. Logic Cốt lõi (Sơ khai)
1. Tách rõ chế độ chỉ đọc để tránh vô tình sửa dữ liệu khi xem báo cáo.
2. Giới hạn khoảng ngày mặc định khi xuất file lớn để bảo vệ RAM của Pi 4.
3. Cho phép khóa tạm nhanh tài khoản công nhân có bất thường kèm yêu cầu `Re-Auth`.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Mở tồn kho / lọc lịch sử"] --> B["Đánh dấu món quá hạn"]
    B --> C["Xuất báo cáo dạng stream"]
    C --> D["Ghi vết người xuất vào audit"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Khoảng lọc quá lớn` | Xuất dữ liệu nhiều tháng cùng lúc gây nặng Pi 4 | Yêu cầu chia nhỏ khoảng ngày trước khi xuất |
| `Khóa tài khoản thiếu quyền` | Chưa xác thực lại `Re-Auth` (`E302`) | Bật hộp thoại xác nhận lại trước khi thực thi |

## 6. Điểm Mở để Bạn Quyết định
- Ngưỡng số giờ cảnh báo dụng cụ mượn quá hạn (ví dụ `8h` hết ca hay `24h`) áp dụng chung hay theo từng nhóm đồ?
- Định dạng xuất báo cáo ưu tiên nhất của xưởng là CSV (mở Excel), XLSX, hay PDF in sẵn?
- Có cần thêm biểu đồ tổng hợp top dụng cụ hay mượn/lỗi nhất ngay trên dashboard không?
