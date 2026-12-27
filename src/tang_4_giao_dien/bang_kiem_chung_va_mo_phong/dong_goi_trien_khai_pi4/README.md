# Thành phần Con: Đóng gói & Triển khai Thử Raspberry Pi 4 (`src/tang_4_giao_dien/bang_kiem_chung_va_mo_phong/dong_goi_trien_khai_pi4/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Tạo gói triển khai gọn nhẹ, tái lập được để nạp thử lên Raspberry Pi 4 mà không kéo theo dữ liệu nhạy cảm hay rác phát triển.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_4_giao_dien/bang_kiem_chung_va_mo_phong/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Danh sách file whitelist từ mã nguồn và cờ tùy chọn đính kèm bộ ảnh mẫu chuẩn.
- **Đầu ra:** Tệp nén gói triển khai (`rpi4_v2_bundle.tar.gz`) và kịch bản chạy kiểm chứng tự động trên Pi 4.

## 3. Logic Cốt lõi (Sơ khai)
1. Chặn cứng mọi đường dẫn dữ liệu nội bộ (`scratch_crops/`, `data/custody.db`, `.archive/`).
2. Kèm file kiểm tra cài đặt môi trường và đo đạc nhiệt độ, RAM, tốc độ thực tế trên ARM64.
3. Luôn kiểm tra `pytest` sạch trước khi xuất gói triển khai mới.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Kiểm thử sạch trên máy dev"] --> B["Lọc whitelist & chặn data cấm"]
    B --> C["Đóng gói .tar.gz + script Pi"]
    C --> D["Chạy kiểm chứng trên Pi 4"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Chạm đường dẫn cấm` | Danh sách đóng gói chứa thư mục dữ liệu thật/nội bộ | Dừng xuất gói ngay lập tức bằng lỗi `ValueError` |
| `Môi trường Pi thiếu gói` | Sai phiên bản thư viện hệ thống ARM64 | Ghi rõ lỗi ở bước cài đặt, không chạy dở dang |

## 6. Điểm Mở để Bạn Quyết định
- Khi triển khai chính thức, bạn muốn cập nhật bằng gói `.tar.gz`, `git pull`, hay đóng gói thành `.deb`/`systemd` bundle?
- Có cần cài đặt sẵn `systemd` service mẫu kèm tự khởi động lại trong gói đóng gói không?
- Sau khi kiểm chứng trên Pi 4 xong, báo cáo kết quả (`JSON`) sẽ lưu tại đâu để so sánh giữa các phiên bản?
