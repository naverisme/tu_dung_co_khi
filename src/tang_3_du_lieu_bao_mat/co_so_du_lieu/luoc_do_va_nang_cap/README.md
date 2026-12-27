# Thành phần Con: Lược đồ & Nâng cấp Migration DB (`src/tang_3_du_lieu_bao_mat/co_so_du_lieu/luoc_do_va_nang_cap/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Quản lý cấu trúc bảng CSDL chuẩn (`../schema_chuan.sql`) và quy trình nâng cấp an toàn từng phiên bản mà không làm mất dữ liệu lịch sử đang chạy.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_3_du_lieu_bao_mat/co_so_du_lieu/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Phiên bản lược đồ hiện tại trong `schema_migrations` và tập lệnh nâng cấp tuần tự.
- **Đầu ra:** CSDL đã đạt phiên bản mới nhất, bật đủ `WAL`, `synchronous=FULL`, `foreign_keys=ON`.

## 3. Logic Cốt lõi (Sơ khai)
1. Chạy migration có đánh số thứ tự kèm checksum để phát hiện file bị sửa ngoài ý muốn.
2. Tự sao lưu một bản trước khi áp dụng nâng cấp bảng lớn; lỗi giữa chừng thì quay lui nguyên vẹn.
3. Luôn kiểm tra `PRAGMA integrity_check` ngay sau khi khởi động và sau nâng cấp.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Khởi động app"] --> B["Đọc schema_migrations"]
    B --> C["Sao lưu + chạy bản nâng cấp"]
    C --> D["Kiểm toàn vẹn DB"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Checksum migration lệch` | File migration cũ từng chạy bị chỉnh sửa tay | Dừng khởi động ngay để tránh hỏng cấu trúc dữ liệu |
| `Lỗi nâng cấp giữa chừng` | Thiếu dung lượng đĩa hoặc câu lệnh SQL lỗi | Rollback transaction và giữ nguyên bản sao lưu trước đó |

## 6. Điểm Mở để Bạn Quyết định
- Bạn sẽ giữ 1 file SQLite duy nhất cho toàn bộ hệ thống hay muốn tách riêng database nhật ký kiểm toán?
- Khi nào bạn muốn thực hiện chuyển đổi từ bảng v2 hiện tại (`ledger.py`) sang `schema_chuan.sql` đầy đủ?
- Có áp dụng công cụ migration nhẹ tự viết bằng Python thuần hay dùng thư viện ngoài?
