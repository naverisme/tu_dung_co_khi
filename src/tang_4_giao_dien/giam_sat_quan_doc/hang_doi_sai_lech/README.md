# Thành phần Con: Hàng đợi Sai lệch & Giải tỏa (`SCR-SUP-01/02`) (`src/tang_4_giao_dien/giam_sat_quan_doc/hang_doi_sai_lech/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Cung cấp không gian tập trung để Quản đốc xem rõ từng sự cố đang mở, kiểm chứng ảnh `BEFORE`/`AFTER`/`OVERLAY` và lập biên bản giải tỏa.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_4_giao_dien/giam_sat_quan_doc/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Danh sách `discrepancies` đang mở, ảnh bằng chứng đã xác minh SHA-256 và lệnh giải tỏa kèm `Re-Auth`.
- **Đầu ra:** Yêu cầu giải tỏa gửi về quy trình `W3` và trạng thái cập nhật hàng đợi theo thời gian thực.

## 3. Logic Cốt lõi (Sơ khai)
1. Ưu tiên đưa các phiếu đang khóa xoay khay (`BLOCK_ROTATION`) lên đầu danh sách.
2. Không hiển thị ảnh nếu phát hiện lỗi checksum (`E502`); thay bằng khung cảnh báo đỏ.
3. Bắt buộc nhập lại PIN/mật khẩu (`Re-Auth`) và ghi chú giải trình trước khi gửi biên bản giải tỏa.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Mở hàng đợi sai lệch"] --> B["Xem ảnh BEFORE/AFTER/OVERLAY"]
    B --> C["Chọn hành động + ghi chú + Re-Auth"]
    C --> D["Gửi W3 giải tỏa & cập nhật"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Ảnh lỗi checksum` | Kho bằng chứng trả `E502` khi tải ảnh | Khóa hiển thị ảnh hỏng, cảnh báo nghi ngờ can thiệp dữ liệu |
| `Tự duyệt / thiếu Re-Auth` | Nhận `E304` hoặc `E302` từ backend | Giữ nguyên phiếu `OPEN`, báo rõ lý do từ chối |

## 6. Điểm Mở để Bạn Quyết định
- Bạn muốn giao diện hiển thị ảnh `BEFORE` và `AFTER` song song hai bên hay thanh kéo trượt so sánh đè lớp?
- Có cần thêm nút xuất 1 phiếu sự cố ra PDF để in ký tay kẹp hồ sơ nội bộ không?
- Thông báo phiếu mới cho Quản đốc chỉ hiển thị trên web nội bộ hay cần bắn thêm cảnh báo qua kênh LAN/email?
