# Thành phần Con: Màn hình Chọn Dụng cụ (`SCR-OP-02`) (`src/tang_4_giao_dien/kiosk_cong_nhan/man_hinh_chon_do/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Giúp công nhân chọn đúng thao tác (`Mượn` / `Trả`) và đúng khay/dụng cụ trong ít lần chạm nhất mà không lộ thông tin không liên quan.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_4_giao_dien/kiosk_cong_nhan/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Danh sách khay đang hoạt động, nhóm dụng cụ user được phép và các món user đang giữ.
- **Đầu ra:** Lệnh `SELECT_TRAY_INTENT` gửi sang quy trình `W1` kèm nút hủy/đăng xuất nhanh.

## 3. Logic Cốt lõi (Sơ khai)
1. Chỉ hiển thị các nhóm đồ nằm trong quyền hạn của người dùng; đánh dấu rõ khay đang khóa hoặc bảo trì.
2. Hiển thị đồng hồ đếm ngược tự đăng xuất nếu người dùng không chạm màn hình.
3. Khóa tạm nút ngay khi vừa chạm để tránh gửi trùng lệnh xoay khay xuống PLC.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Đăng nhập xong"] --> B["Chọn MƯỢN hoặc TRẢ"]
    B --> C["Chọn khay / món hợp lệ"]
    C --> D["Gửi lệnh gọi khay (W1)"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Quá thời gian chờ` | Không thao tác quá `45s` | Tự động hủy phiên, quay về màn đăng nhập |
| `Khay bị khóa` | Khay đang có sai lệch chưa giải tỏa hoặc bảo trì | Vô hiệu hóa nút chọn khay và ghi chú chờ quản đốc |

## 6. Điểm Mở để Bạn Quyết định
- Bạn muốn công nhân chọn theo ảnh/tên dụng cụ cụ thể hay chọn theo số thứ tự khay?
- Khi bấm `Trả đồ`, màn hình có nên lọc sẵn duy nhất các món chính người đó đang giữ không?
- Có cần ô tìm kiếm nhanh bằng mã vật tư hay danh sách thẻ lớn dễ chạm hơn?
