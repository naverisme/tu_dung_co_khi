# Thành phần Con: Bộ Kịch bản Giả lập Kiểm chứng (`src/tang_4_giao_dien/bang_kiem_chung_va_mo_phong/kich_ban_gia_lap/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Chuẩn hóa việc thêm, chạy và đối chiếu các kịch bản lỗi vật lý/nghiệp vụ (bóng đổ, vật giả, đổi tráo, tràn viền, chắn tia Z) mà không cần cắm PLC/camera.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_4_giao_dien/bang_kiem_chung_va_mo_phong/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Ảnh tổng hợp hoặc ảnh mẫu thực tế đã ẩn danh cùng kỳ vọng đầu ra từng kịch bản.
- **Đầu ra:** Báo cáo đạt/rớt từng kịch bản chạy xuyên qua đúng pipeline lõi (tham chiếu `../simulator.py`).

## 3. Logic Cốt lõi (Sơ khai)
1. Mỗi kịch bản tập trung kiểm chứng đúng 1 hiện tượng vật lý hoặc quy tắc nghiệp vụ rõ ràng.
2. Bắt buộc chạy qua chuỗi xử lý thật, không dùng giá trị giả tắt qua thuật toán.
3. Mỗi kịch bản mới phải có kiểm thử tự động đi kèm để không bị thoái hóa về sau.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Chọn / thêm kịch bản"] --> B["Chạy xuyên pipeline thật"]
    B --> C["So khớp kỳ vọng & thời gian"]
    C --> D["Xuất báo cáo PASS / FAIL"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Sai mã kịch bản` | Gọi `scenario_id` không tồn tại trên API | Trả `404` kèm thông báo tra danh sách hợp lệ |
| `Lệch kết quả kỳ vọng` | Sửa thuật toán vô tình làm hỏng 1 kịch bản cũ | Đánh rớt `pytest`, chặn đóng gói triển khai |

## 6. Điểm Mở để Bạn Quyết định
- Bạn muốn bổ sung thêm những kịch bản lỗi thực tế nào từ xưởng (dầu mỡ che tag, sương mờ, lóa đèn LED, đồ mới)?
- Có nên tách riêng nhóm kịch bản ảnh tổng hợp nhanh với nhóm kịch bản ảnh chụp thật dung lượng lớn không?
- Tiêu chuẩn đạt khi chạy kiểm chứng trên Pi 4 bạn muốn giữ `p95 <= 1200 ms` hay siết chặt hơn?
