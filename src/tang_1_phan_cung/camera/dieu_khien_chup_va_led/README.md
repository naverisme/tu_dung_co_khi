# Thành phần Con: Điều khiển Camera & Đồng bộ Đèn LED (`src/tang_1_phan_cung/camera/dieu_khien_chup_va_led/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Cố định hoàn toàn điều kiện quang học (phơi sáng, cân bằng trắng, lấy nét, ánh sáng LED) để màu sắc và bóng đổ ổn định giữa hai lần chụp.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_1_phan_cung/camera/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Thông số cố định (`exposure_us`, `gain`, `focus_value`), thời gian ổn định LED và lệnh chụp.
- **Đầu ra:** Thiết bị camera đã khóa thông số và chu kỳ bật/tắt đèn LED đồng bộ với lúc thu ảnh.

## 3. Logic Cốt lõi (Sơ khai)
1. Từ chối chụp nếu `auto_exposure`, `auto_white_balance` hoặc `auto_focus` chưa được khóa cứng.
2. Bật LED buồng chụp → chờ ổn định độ sáng → chụp → tắt LED để giảm nhiệt và tránh chói.
3. Cho phép dùng driver không đèn (`NoOp`) khi kiểm thử trên máy tính.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Lệnh chụp"] --> B["Kiểm khóa AE/AWB/AF"]
    B --> C["Bật LED & chờ ổn định"]
    C --> D["Thu khung & tắt LED"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Chưa khóa tự động` | Camera còn bật AE/AWB làm lệch mô hình màu nền | Chặn chụp fail-closed (`E105`), báo lỗi cấu hình rõ ràng |
| `Mất thiết bị video` | Không mở được `/dev/video*` hoặc tuột cáp USB/CSI | Đánh dấu camera lỗi trên trạng thái sức khỏe (`E203`) |

## 6. Điểm Mở để Bạn Quyết định
- Bạn sẽ dùng camera USB công nghiệp hay module CSI chính hãng của Raspberry Pi?
- Đèn LED buồng chụp sẽ do Pi kích qua MOSFET/Relay hay giao cho PLC bật tắt?
- Giá trị `exposure_us`, `gain` và thời gian chờ LED ổn định thực tế bạn sẽ chốt sau khi đóng kín buồng sáng?
