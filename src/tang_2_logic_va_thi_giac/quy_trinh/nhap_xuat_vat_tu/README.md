# Thành phần Con: Quy trình Nhập hàng & Xuất hủy Vật tư (`src/tang_2_logic_va_thi_giac/quy_trinh/nhap_xuat_vat_tu/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Kiểm soát chặt mọi thao tác nạp thêm vật tư tiêu hao, bù dụng cụ vào hốc và xuất hủy đồ hỏng mà không tạo kẽ hở gian lận tồn kho.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_2_logic_va_thi_giac/quy_trinh/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Tài khoản `SUPERVISOR`/`ADMIN` (tại tủ + `Re-Auth`), mã phiếu/chứng từ, số lượng khai báo và ảnh/cân `BEFORE`/`AFTER`.
- **Đầu ra:** Giao dịch nhập/xuất hủy đã đối soát khớp camera/cân, cập nhật tồn kho và lưu vết kiểm toán.

## 3. Logic Cốt lõi (Sơ khai)
1. Dùng chung khóa phiên đơn với quy trình mượn/trả để không bao giờ xảy ra xung đột cơ khí.
2. Với vật tư rời: đối soát độ lệch cân so với số lượng khai báo; với hốc dụng cụ: chạy thêm kiểm định vật liệu trên hốc vừa nạp.
3. Xuất hủy bắt buộc gắn mã biên bản và lý do rõ ràng; không được sửa tay số lượng bỏ qua camera/cân.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Re-Auth tại tủ + mã phiếu"] --> B["BEFORE (+ cân nếu có)"]
    B --> C["Nạp / hủy & đóng cửa"]
    C --> D["Đối soát & chốt tồn kho"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Lệch số lượng nạp` | Khối lượng hoặc hình ảnh sau nạp không khớp khai báo (`E103`) | Không cộng tồn kho, giữ ảnh sự cố và chuyển xử lý sai lệch |
| `Thiếu quyền / gọi từ LAN` | Công nhân bấm nạp hàng hoặc gọi từ ngoài tủ (`E303`) | Chặn tuyệt đối và ghi nhật ký truy cập trái phép |

## 6. Điểm Mở để Bạn Quyết định
- Thao tác nhập hàng bắt buộc có mã `PO` từ hệ thống ERP hay cho phép nhập tự do kèm ghi chú tay?
- Có yêu cầu 2 người xác nhận (một người nạp, một người duyệt) với vật tư giá trị cao không?
- Dung sai chênh lệch khối lượng khi nạp linh kiện rời đặt ở mức nửa đơn vị (`0.5 × unit_g`) hay chặt hơn?
