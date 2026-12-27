# Thành phần Con: Dọn Đĩa Tự động & Đối soát Kho ảnh (`src/tang_3_du_lieu_bao_mat/bang_chung/don_dia_va_doi_soat/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Giữ cho Raspberry Pi 4 chạy 24/7 không bao giờ treo vì đầy thẻ nhớ, đồng thời phát hiện sớm file rác `.tmp` hoặc sự lệch pha giữa đĩa và DB.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_3_du_lieu_bao_mat/bang_chung/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Ngưỡng dung lượng đĩa (`80%` bắt đầu dọn, `< 10%` chặn mở phiên), bảng `evidence_files` và cây thư mục.
- **Đầu ra:** Báo cáo số ảnh đã dọn an toàn, file `.tmp` đã thu hồi và danh sách lệch giữa đĩa với DB.

## 3. Logic Cốt lõi (Sơ khai)
1. Dọn sạch file tạm `.tmp` cũ bị bỏ lại sau sự cố sập nguồn.
2. Khi đĩa đầy quá ngưỡng: chỉ xóa lần lượt ảnh `PASS_30D` cũ nhất không gắn phiếu sai lệch đang mở.
3. Đối soát định kỳ giữa đĩa và DB để báo ngay file mồ côi (không có bản ghi) hoặc bản ghi bị mất file.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Kiểm đĩa định kỳ"] --> B["Xóa .tmp cũ & ảnh PASS_30D"]
    B --> C["Đối soát file mồ côi / mất file"]
    C --> D["Cảnh báo E501 nếu vẫn < 10%"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Đĩa chạm ngưỡng nguy hiểm` | Còn `< 10%` trống ngay cả sau khi dọn hết `PASS_30D` | Bật lỗi `E501`, trả `/health/ready=503` và chặn phiên mới |
| `Phát hiện mất file DB` | Bản ghi chưa đánh dấu đã dọn nhưng không thấy file trên đĩa | Ghi cảnh báo `E502` vào nhật ký kiểm toán |

## 6. Điểm Mở để Bạn Quyết định
- Kích thước thẻ nhớ / SSD dự kiến trên tủ thật là bao nhiêu (32 GB, 64 GB, hay 128 GB)?
- Ngưỡng bắt đầu tự dọn đĩa (`80%`) và ngưỡng dừng nhận phiên (`< 10%`) có phù hợp với xưởng không?
- Khi tìm thấy file ảnh mồ côi không có trong DB, hệ thống nên cách ly sang thư mục kiểm tra hay xóa luôn?
