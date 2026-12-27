# Thành phần Con: Màn hình Cửa & Kết quả (`SCR-OP-03/04`) (`src/tang_4_giao_dien/kiosk_cong_nhan/man_hinh_cua_va_ket_qua/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Hướng dẫn trực quan lúc cửa đang mở, cảnh báo tia chắn Z và trả kết quả kiểm định dễ hiểu trong 1 giây nhìn.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_4_giao_dien/kiosk_cong_nhan/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Trạng thái cửa, đếm ngược `120s`, tia Z-Beam và quyết định kèm ảnh `OVERLAY` từ Tầng 2.
- **Đầu ra:** Lệnh xác nhận mở lại sửa (nếu được phép) hoặc tự quay về màn chờ sau khi hoàn tất.

## 3. Logic Cốt lõi (Sơ khai)
1. Hiện đếm ngược thời gian mở cửa và nhắc hạ vật thấp khi tia Z bị chắn.
2. Khi `PASS`: nền xanh, thông báo ngắn gọn và tự đăng xuất sau vài giây.
3. Khi lỗi cho phép tự sửa: vẽ vòng đỏ đúng hốc lỗi và nút `Mở lại sửa`; khi lỗi nghiêm trọng: ẩn nút sửa và báo chờ quản đốc.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Cửa mở + đếm ngược"] --> B["Đóng cửa -> đang kiểm"]
    B --> C["PASS (xanh -> tự thoát)"]
    B --> D["Vòng đỏ sửa / Báo khóa"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Quá giờ mở cửa` | Chưa đóng cửa khi đồng hồ chạm hạn (`E402`) | Đổi nền cảnh báo vàng/đỏ nhấp nháy kèm thông báo nhắc |
| `Lỗi khóa cứng` | Nhận `SPOOF`, `SWAP`, `REVIEW` hoặc hết lượt sửa | Ẩn nút mở lại sửa, hiện hướng dẫn gọi Quản đốc |

## 6. Điểm Mở để Bạn Quyết định
- Khi `PASS`, có cần hiển thị tóm tắt danh sách các món vừa mượn/trả hay chỉ cần dấu tích xanh lớn?
- Nút `Đã hiểu` trên màn hình báo khóa có nên giữ tối thiểu mấy giây để công nhân đọc kịp không?
- Có cần phát kèm câu nhắc bằng âm thanh/giọng nói cục bộ (offline) khi đặt kênh hoặc quên đóng cửa không?
