# Thành phần Con: Quy trình Cài đặt & Hiệu chỉnh Khay (`src/tang_2_logic_va_thi_giac/quy_trinh/cai_dat_khay/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Đảm bảo không bao giờ sửa trực tiếp cấu hình thị giác của khay đang chạy thật; mọi thay đổi phải qua bản nháp, chạy thử đạt chuẩn mới phát hành.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_2_logic_va_thi_giac/quy_trinh/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Ảnh hiệu chỉnh, danh sách vùng hốc, ảnh mẫu rỗng/đủ/thử lỗi và tài khoản `ADMIN`.
- **Đầu ra:** Phiên bản cấu hình khay mới (`vN`) có mã kiểm tra toàn vẹn hoặc khôi phục về bản cũ (`v(N-1)`).

## 3. Logic Cốt lõi (Sơ khai)
1. Khóa riêng khay đang bảo trì (`MAINTENANCE`) để không gián đoạn các khay khác trong tủ.
2. Bắt buộc chạy thử (`DRY-RUN`) kiểm đủ các tình huống (rỗng, đủ đồ, đặt kênh, vật giả) trước khi mở nút phát hành.
3. Giữ lại phiên bản cũ đã kiểm chứng để quay lui (`ROLLBACK`) nhanh khi gặp sự cố thực địa.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Bật bảo trì khay"] --> B["Tạo DRAFT (tag + hốc + nền)"]
    B --> C["Chạy thử DRY-RUN"]
    C --> D["Phát hành vN hoặc quay lui"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `DRY-RUN chưa đạt` | Còn báo lỗi giả, sai số nắn phẳng cao hoặc bỏ sót lỗi thử | Khóa cứng nút phát hành, yêu cầu chỉnh lại bản nháp |
| `Khay đang bận` | Cố bật bảo trì khi công nhân đang giữ phiên mở tủ | Từ chối (`E401`), chờ phiên hiện tại đóng sạch |

## 6. Điểm Mở để Bạn Quyết định
- Bạn muốn lưu tối đa bao nhiêu phiên bản profile cũ (`v(N-1)..v(N-k)`) cho mỗi khay để quay lui?
- Có bắt buộc chụp kèm ảnh kiểm thử vật giả cho mọi loại khay trước khi cho phép phát hành không?
- Việc vẽ vùng đa giác hốc dụng cụ sẽ ưu tiên vẽ tay trên web hay gợi ý tự động để kỹ sư chỉnh lại?
