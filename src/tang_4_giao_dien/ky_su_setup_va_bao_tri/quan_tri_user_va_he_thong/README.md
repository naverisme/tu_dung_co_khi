# Thành phần Con: Quản trị User & Sức khỏe 24/7 (`SCR-ENG-03/04`) (`src/tang_4_giao_dien/ky_su_setup_va_bao_tri/quan_tri_user_va_he_thong/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Tập trung toàn bộ công cụ vận hành 24/7 của `ADMIN`: quản lý tài khoản nhân viên (`W5`), theo dõi tài nguyên Pi 4, sao lưu/khôi phục và xuất gói chẩn đoán.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_4_giao_dien/ky_su_setup_va_bao_tri/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Lệnh quản trị `W5`, chỉ số hệ thống (CPU, nhiệt SoC, RAM, đĩa trống) và lệnh backup/restore/export.
- **Đầu ra:** Thao tác quản trị đã kiểm `Re-Auth + TOTP` và gói chẩn đoán `.zip` đã tự động che bí mật.

## 3. Logic Cốt lõi (Sơ khai)
1. Ẩn vĩnh viễn mọi trường băm mật khẩu/PIN/TOTP khỏi phản hồi trả về giao diện.
2. Cảnh báo màu theo ngưỡng trên đĩa trống, nhiệt độ SoC và trạng thái Watchdog/UPS.
3. Tự động che mọi secret/token trước khi nén gói hộp đen chẩn đoán `.zip`.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Bảng Admin & Sức khỏe Pi 4"] --> B["Quản trị User (W5)"]
    A --> C["Backup / Restore (TOTP)"]
    A --> D["Xuất hộp đen đã che bí mật"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Quá nhiệt / đầy đĩa` | Nhiệt SoC vượt ngưỡng hoặc đĩa trống `< 10%` | Hiện cảnh báo đỏ nổi bật kèm hướng dẫn dọn/kiểm tra quạt |
| `Khôi phục sai checksum` | File backup lỗi hoặc thiếu xác thực hai lớp | Từ chối (`E302`/`E502`), bảo toàn hệ thống đang chạy |

## 6. Điểm Mở để Bạn Quyết định
- Bạn muốn thêm nút cập nhật phần mềm offline từ USB (có kiểm chữ ký) ngay trong màn hình này không?
- Thời lượng log hệ thống mặc định đưa vào gói hộp đen `.zip` là `24h` hay `7` ngày gần nhất?
- Có cần hiển thị biểu đồ nhiệt độ/RAM 24h gần nhất hay chỉ số tức thời là đủ?
