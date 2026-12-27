# Thành phần Con: Xác thực & Vòng đời Phiên Đăng nhập (`src/tang_3_du_lieu_bao_mat/bao_mat/xac_thuc_va_phien/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Xác minh danh tính người dùng theo đúng mức độ rủi ro của từng vai trò và kiểm soát chặt thời gian sống của phiên làm việc.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_3_du_lieu_bao_mat/bao_mat/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Thông tin đăng nhập (`RFID+PIN`, `Password`, `TOTP`), kênh gọi (`KIOSK_LOCAL`/`LAN_WEB`) và IP khách.
- **Đầu ra:** Phiên `auth_sessions` lưu dạng băm token kèm hạn hết hiệu lực và trạng thái thu hồi.

## 3. Logic Cốt lõi (Sơ khai)
1. Mật khẩu/PIN bắt buộc lưu bằng hàm băm chống dò (Argon2id tinh chỉnh vừa sức Pi 4); cấm lưu thô.
2. Đếm số lần đăng nhập sai liên tiếp để khóa tạm tài khoản chống dò mật khẩu.
3. Áp dụng thời gian tự hết hạn (idle timeout) ngắn cho Kiosk công nhân và vừa đủ cho quản đốc/kỹ sư.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Thông tin đăng nhập"] --> B["Kiểm khóa tạm + Argon2id/TOTP"]
    B --> C["Cấp token băm + hạn phiên"]
    C --> D["Hết giờ hoặc logout -> thu hồi"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Sai thông tin / bị khóa` | Nhập sai PIN/mật khẩu vượt ngưỡng liên tiếp | Từ chối (`E301`), khóa tạm tài khoản và ghi nhận thời gian mở khóa |
| `Phiên hết hạn` | Token đã quá `expires_at` hoặc bị thu hồi sau đổi thẻ | Buộc đăng nhập lại từ đầu, xóa dữ liệu tạm trên màn hình |

## 6. Điểm Mở để Bạn Quyết định
- Số lần nhập sai tối đa (`5` lần) và thời gian khóa tạm (`5` phút) có phù hợp với ca trực thực tế không?
- Bạn có bắt buộc bật `TOTP offline` (mã 6 số trên điện thoại) cho tài khoản `ADMIN` ngay từ bản đầu không?
- Thời gian tự đăng xuất không thao tác cho từng vai trò (`45s` / `15p` / `10p`) bạn muốn điều chỉnh lại không?
