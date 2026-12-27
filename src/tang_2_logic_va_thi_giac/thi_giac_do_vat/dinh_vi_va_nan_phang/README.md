# Thành phần Con: Định vị Marker & Nắn phẳng Khay (`src/tang_2_logic_va_thi_giac/thi_giac_do_vat/dinh_vi_va_nan_phang/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Khử méo ống kính và biến đổi góc nhìn về mặt phẳng chuẩn (tỷ lệ `px/mm` biết trước) để mọi phép đo hốc phía sau là bất biến với rung/lệch khay nhẹ.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_2_logic_va_thi_giac/thi_giac_do_vat/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Ảnh thô BGR từ camera và thông số nội tại ống kính (`K`, `D`) cùng bố trí marker chuẩn.
- **Đầu ra:** Ảnh khay đã nắn phẳng (`800×400` mặc định) kèm sai số chiếu ngược (`reproj_err_px`).

## 3. Logic Cốt lõi (Sơ khai)
1. Chỉnh méo quang học trước khi tìm 4 góc định vị để tăng độ chính xác hình học.
2. Tính phép biến đổi Homography và kiểm tra sai số chiếu ngược cùng diện tích tứ giác.
3. Từ chối chạy kiểm đếm nếu thiếu marker hoặc độ lệch vượt ngưỡng an toàn.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Ảnh thô BGR"] --> B["Khử méo K, D"]
    B --> C["Tìm 4 AprilTag & Homography"]
    C --> D["Ảnh phẳng chuẩn hoặc lỗi E105"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Che / mất marker` | Dầu mỡ, bóng hoặc dụng cụ che khuất 1 trong 4 góc | Fail-closed trả `E105` (yêu cầu chụp lại hoặc kiểm tra khay) |
| `Sai số phẳng cao` | Tứ giác méo bất thường hoặc khay bị kênh nặng | Không đo đếm tiếp trên ảnh sai tỷ lệ |

## 6. Điểm Mở để Bạn Quyết định
- Bạn dùng loại marker `AprilTag 36h11`, `ArUco` hay dấu cơ khí in laser cố định trên thành khay?
- Độ phân giải ảnh phẳng chuẩn bạn giữ `800×400 @ 2 px/mm` hay tăng lên khi gặp chi tiết siêu nhỏ?
- Ngưỡng sai số chiếu ngược (`<= 2.0 px`) có cần siết chặt hơn (`<= 1.0 px`) trên tủ thật không?
