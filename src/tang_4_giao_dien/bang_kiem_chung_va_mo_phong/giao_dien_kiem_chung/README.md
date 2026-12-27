# Thành phần Con: Giao diện Web Kiểm chứng Offline (`src/tang_4_giao_dien/bang_kiem_chung_va_mo_phong/giao_dien_kiem_chung/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Cung cấp màn hình thử nghiệm trực quan để kiểm tra nhanh thuật toán, xem ảnh `BEFORE`/`AFTER`/`OVERLAY` và giả lập giải tỏa lỗi mà không cần Internet.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_4_giao_dien/bang_kiem_chung_va_mo_phong/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Kết quả từ API kiểm soát số lượng (`../api.py`) và API mô phỏng (`../sim_api.py`).
- **Đầu ra:** Trang web tĩnh cục bộ (`../static/v2_quantity.html`) không gọi tài nguyên CDN bên ngoài.

## 3. Logic Cốt lõi (Sơ khai)
1. Cấm tuyệt đối nhúng URL bên ngoài để đảm bảo chạy ổn định trong mạng xưởng cô lập.
2. Chỉ dùng để kiểm chứng/demo; khi lên tủ thật sẽ khóa quyền và tách hẳn sang 3 giao diện vai trò riêng.
3. Hiển thị rõ số liệu đo thời gian xử lý và lý do quyết định từng hốc.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Mở trang kiểm chứng"] --> B["Gọi API sim / quantity"]
    B --> C["Hiển thị ảnh & số liệu hốc"]
    C --> D["Thử giải tỏa phiếu mô phỏng"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Rò rỉ tài nguyên mạng` | Chèn nhầm font/CSS/JS từ CDN bên ngoài | Bài kiểm thử offline đánh rớt ngay lập tức |
| `Gửi giải tỏa thiếu ghi chú` | Biểu mẫu thiếu lý do hoặc sai mã hành động | API trả `400`, giữ nguyên phiếu để kiểm tra |

## 6. Điểm Mở để Bạn Quyết định
- Sau khi bắt đầu xây giao diện vai trò thật, bạn muốn giữ lại trang kiểm chứng này cho kỹ sư hay ẩn sau cờ cấu hình dev?
- Có cần thêm nút tải ảnh từ máy tính lên để thử trực tiếp thuật toán ngay trên trang này không?
- Bạn muốn đổi bố cục hiển thị các chỉ số nào cho dễ đọc hơn khi đánh giá độ chính xác?
