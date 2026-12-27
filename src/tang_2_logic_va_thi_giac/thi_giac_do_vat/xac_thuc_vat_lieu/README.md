# Thành phần Con: Xác thực Vật liệu Chống Vật giả (`src/tang_2_logic_va_thi_giac/thi_giac_do_vat/xac_thuc_vat_lieu/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Phát hiện trường hợp nhét bìa carton, gỗ, nhựa hoặc ảnh in giả có hình dáng giống dụng cụ để đánh lừa kiểm đếm hình học.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_2_logic_va_thi_giac/thi_giac_do_vat/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Ảnh vùng cắt hốc trả lại, đặc trưng bề mặt/embedding mẫu lúc cài đặt và cấu hình mô hình cục bộ.
- **Đầu ra:** Kết quả đạt/nghi vật giả kèm điểm tương đồng toàn cục và theo từng mảnh lưới (`patch`).

## 3. Logic Cốt lõi (Sơ khai)
1. Chỉ kích hoạt chọn lọc trên hốc mới trả vào hoặc nghi đổi tráo để tiết kiệm CPU trên Pi 4.
2. Kết hợp so sánh toàn cục với lưới ô nhỏ (`4×4`) nhằm bắt cả lỗi che lấp/thay thế một phần.
3. Không bao giờ được ghi đè lên các lỗi an toàn cơ khí (`HAZARD`, `FOD`, `REVIEW`).

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Hốc mới trả / nghi tráo"] --> B["Trích đặc trưng bề mặt"]
    B --> C["So điểm toàn cục & lưới patch"]
    C --> D["PASS hoặc MATERIAL_SPOOF"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Nghi vật giả` | Điểm tương đồng thấp hơn ngưỡng chuẩn ở toàn cục hoặc nhiều ô | Khóa ngay (`E103`), không cho công nhân tự mở sửa xóa dấu vết |
| `Thiếu file mô hình` | Không tìm thấy mô hình cục bộ khi bật kiểm tra AI | Fail-closed trả `E105`, tuyệt đối không tự mặc định cho qua |

## 6. Điểm Mở để Bạn Quyết định
- Bạn sẽ dùng đặc trưng thủ công kết hợp (nhẹ, xác định) hay mô hình `ONNX INT8` nhỏ (như MobileNet/DINO nhỏ) trên Pi 4?
- Với dụng cụ bị bám dầu/xước theo thời gian, bạn cập nhật lại mẫu tham chiếu theo chu kỳ nào?
- Ngưỡng `min_global_cosine` và `min_patch_cosine` sẽ tinh chỉnh trên bộ ảnh lỗi giả thực tế của xưởng?
