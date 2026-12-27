# Thành phần Con: Sổ cái Giao dịch & Tồn kho Hốc (`src/tang_3_du_lieu_bao_mat/co_so_du_lieu/so_cai_va_ton_kho/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Đóng vai trò nguồn sự thật duy nhất về việc dụng cụ nào đang trong tủ, ai đang giữ món gì và lịch sử mọi giao dịch không thể tẩy xóa.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_3_du_lieu_bao_mat/co_so_du_lieu/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Quyết định đối soát từ quy trình `W1`/`W4` và biên bản giải tỏa từ `W3`.
- **Đầu ra:** Cập nhật nguyên tử `pockets`, thêm dòng bất biến vào `transactions` và mở `discrepancies` khi có lệch.

## 3. Logic Cốt lõi (Sơ khai)
1. Gộp mọi bước ghi kết thúc phiên vào đúng 1 transaction `BEGIN IMMEDIATE` để đảm bảo nguyên tử.
2. Chống ghi trùng bằng khóa idempotent (`op_session_id` / `tx_id`).
3. Khóa cứng chống `UPDATE`/`DELETE` trên bảng giao dịch bằng trigger ngay trong CSDL.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Quyết định giao dịch"] --> B["BEGIN IMMEDIATE"]
    B --> C["Ghi transactions + cập nhật pockets"]
    C --> D["Giải phóng khóa & COMMIT"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Ghi trùng giao dịch` | Thử lại do mất phản hồi mạng gửi lại cùng mã giao dịch | Trả về kết quả đã ghi trước đó (idempotent), không cộng trừ đúp |
| `Cố sửa/xóa lịch sử` | Lệnh cố tình `UPDATE` hoặc `DELETE` bảng bất biến | Trigger SQLite hủy ngay (`ABORT`), báo lỗi `E502` |

## 6. Điểm Mở để Bạn Quyết định
- Bạn muốn lưu số lượng dụng cụ rời theo từng hốc riêng hay gom chung theo mã vật tư (`tool_code`)?
- Có cần lưu thêm giá tiền/khấu hao dụng cụ trong bảng tồn kho để phục vụ báo cáo tài chính không?
- Chính sách khi bị khóa đồng thời SQLite (`SQLITE_BUSY`) sẽ chờ tối đa bao nhiêu giây trước khi báo lỗi?
