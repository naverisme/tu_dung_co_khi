# Thành phần Con: Chính sách Bảo lưu & Khóa Pháp lý (`src/tang_3_du_lieu_bao_mat/bang_chung/chinh_sach_bao_luu/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Phân biệt rõ ảnh giao dịch bình thường với ảnh phục vụ điều tra sự cố để không bao giờ xóa nhầm bằng chứng quan trọng.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_3_du_lieu_bao_mat/bang_chung/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Loại kết quả giao dịch (`PASS` vs có `discrepancies`) hoặc lệnh khóa pháp lý từ Quản đốc/Admin.
- **Đầu ra:** Nhãn `retention_class` chuẩn (`PASS_30D`, `INCIDENT_180D`, `LEGAL_HOLD`) gắn chặt vào từng bản ghi ảnh.

## 3. Logic Cốt lõi (Sơ khai)
1. Giao dịch bình thường giữ ngắn hạn (`PASS_30D`); giao dịch phát sinh sai lệch tự động nâng hạng `INCIDENT_180D`.
2. Hỗ trợ nâng hạng lên `LEGAL_HOLD` (không bao giờ bị job tự động xóa) khi có sự cố cần điều tra kéo dài.
3. Cấm hạ cấp tự động từ mức bảo lưu cao xuống mức thấp hơn.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Ghi ảnh mới PASS_30D"] --> B["Phát sinh sai lệch?"]
    B -->|"Có"| C["Nâng INCIDENT_180D"]
    C --> D["Khóa tay LEGAL_HOLD nếu cần"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Hạ cấp trái phép` | Yêu cầu tự động chuyển `LEGAL_HOLD` về `PASS_30D` | Chặn cứng, chỉ cho phép mở khóa tay bằng quyền cao + ghi log |
| `Mở khóa thiếu lý do` | Gỡ trạng thái bảo lưu sự cố mà không có ghi chú | Từ chối thao tác, giữ nguyên mức bảo lưu hiện tại |

## 6. Điểm Mở để Bạn Quyết định
- Thời hạn giữ ảnh giao dịch bình thường (`30` ngày) và ảnh sự cố (`180` ngày) bạn có muốn đổi theo dung lượng thẻ?
- Chỉ `ADMIN` hay cả `SUPERVISOR` đều được quyền bật/gỡ nhãn `LEGAL_HOLD`?
- Trước khi ảnh sự cố hết hạn 180 ngày, có cần tự động sao lưu ra NAS trước khi dọn không?
