# Thành phần Con: Wizard Cài đặt Khay (`SCR-ENG-01`) (`src/tang_4_giao_dien/ky_su_setup_va_bao_tri/wizard_cai_dat_khay/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Dẫn dắt kỹ sư hiệu chỉnh khay mới theo từng bước rõ ràng, khóa chặt bước phát hành tới khi chạy thử đạt đủ tiêu chí an toàn.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_4_giao_dien/ky_su_setup_va_bao_tri/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Thao tác vẽ/nhập thông số hốc, ảnh mẫu hiệu chỉnh, kết quả `DRY-RUN` và xác nhận `Re-Auth + TOTP`.
- **Đầu ra:** Lệnh tạo bản nháp, phát hành phiên bản mới (`vN`) hoặc quay lui (`ROLLBACK`) gửi xuống quy trình `W2`.

## 3. Logic Cốt lõi (Sơ khai)
1. Chia thành các bước tuyến tính: Bảo trì khay → Hiệu chỉnh/AprilTag → Vẽ hốc → Chụp nền/đủ → Chạy thử → Phát hành.
2. Hiển thị trực tiếp trạng thái đạt/chưa đạt của từng tiêu chí kiểm thử.
3. Không bao giờ cho phép sửa đè trực tiếp lên phiên bản đang chạy.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Bảo trì khay"] --> B["Camera + Tag + Vẽ hốc"]
    B --> C["Chạy thử DRY-RUN"]
    C --> D["Phát hành vN / Quay lui"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Tiêu chí còn đỏ` | Chưa chạy `DRY-RUN` hoặc sai số cao | Khóa nút `PUBLISH`, tô đỏ đúng bước cần sửa |
| `Quay lui thiếu xác thực` | Thiếu `TOTP + Re-Auth` (`E302`) | Chặn lệnh `ROLLBACK` tới khi xác thực đủ |

## 6. Điểm Mở để Bạn Quyết định
- Bạn muốn vẽ vùng hốc dụng cụ bằng đa giác tự do hay hình chữ nhật xoay cho nhanh khi setup?
- Có cần tính năng sao chép bố cục hốc từ một khay tương tự sang khay mới không?
- Sau khi cài đặt xong khay mới, có yêu cầu xuất báo cáo nghiệm thu hiệu chỉnh lưu trữ riêng không?
