# Thành phần Con: Sao lưu Trực tuyến & Phục hồi DB (`src/tang_3_du_lieu_bao_mat/co_so_du_lieu/sao_luu_va_phuc_hoi/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Bảo đảm tủ chạy 24/7 có thể phục hồi nhanh dữ liệu khi hỏng thẻ nhớ microSD hoặc thao tác nhầm, không làm hỏng file khi đang có người dùng.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_3_du_lieu_bao_mat/co_so_du_lieu/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Lịch chạy định kỳ, ổ đích sao lưu (USB phụ/NAS nội bộ) hoặc tệp backup cần khôi phục.
- **Đầu ra:** Bản sao lưu SQLite nhất quán kèm file checksum `SHA-256` và báo cáo kết quả kiểm thử khôi phục.

## 3. Logic Cốt lõi (Sơ khai)
1. Dùng API sao lưu trực tuyến của SQLite (`sqlite3.backup`) thay vì copy file nóng dễ gây hỏng WAL.
2. Chạy `wal_checkpoint` định kỳ để file `-wal` không phình lớn trên thẻ nhớ.
3. Chỉ cho phép khôi phục khi xác minh đúng checksum, kiểm `integrity_check` và có xác nhận quyền cao nhất.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Lịch sao lưu / lệnh tay"] --> B["sqlite3.backup + WAL checkpoint"]
    B --> C["Tạo SHA-256 & lưu ngoài thẻ"]
    C --> D["Khôi phục thử định kỳ"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Đĩa sao lưu đầy / rút mất` | Không ghi được bản sao sang USB/mạng nội bộ | Ghi cảnh báo đỏ trên bảng sức khỏe (`E501`), giữ nguyên bản cũ |
| `Backup hỏng checksum` | Tệp phục hồi bị lỗi bit hoặc bị sửa lén | Từ chối ghi đè DB thật (`E502`), giữ hệ thống đang chạy |

## 6. Điểm Mở để Bạn Quyết định
- Tần suất sao lưu tự động bạn chọn (mỗi giờ, cuối mỗi ca, hay 1 lần mỗi đêm)?
- Đích lưu bản sao lưu ngoài thẻ nhớ sẽ là USB công nghiệp cắm sẵn, ổ SSD, hay thư mục mạng NAS nội bộ?
- Bạn muốn giữ tối đa bao nhiêu bản sao lưu xoay vòng (`7` ngày, `30` ngày, hay `90` ngày)?
