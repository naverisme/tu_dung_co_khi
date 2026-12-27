# Đặc tả Giao diện Giám sát Quản đốc (`src/tang_4_giao_dien/giam_sat_quan_doc/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Màn hình nghiệp vụ cho `SUPERVISOR` theo dõi tồn kho, xử lý sai lệch, giải tỏa khóa khay và xuất báo cáo kiểm toán.
- **Ranh giới:** Mở được trên LAN nội bộ (HTTPS), nhưng **mở tủ khẩn cấp bắt buộc có mặt tại tủ (`127.0.0.1`)**. Không được sửa tham số Vision hoặc xóa lịch sử.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **4 tab chức năng:** (1) Hàng đợi sai lệch (`Discrepancy Inbox`) kèm ảnh `Before / After / Overlay`, (2) Tồn kho & đồ quá hạn, (3) Lịch sử giao dịch bất biến, (4) Xuất báo cáo CSV/PDF.
- **Biên bản giải tỏa bắt buộc:** `supervisor_id`, `resolution_code` (`CONFIRMED_LOSS`, `FALSE_ALARM_RESCAN`, `REPLACED_TOOL`, `SCRAPPED_DAMAGED`), `resolution_note` (không để trống).

## 3. Logic Cốt lõi
1. **Xác thực lại (Re-Auth):** mọi lệnh giải tỏa/mở khẩn/khóa tạm công nhân đều yêu cầu nhập lại PIN/mật khẩu (`token` hết hạn sau `60s`).
2. **Chống tự duyệt lỗi (`No Self-Approval`):** backend chặn `403` nếu chính Quản đốc gây ra phiếu sai lệch.
3. **Ghi vết truy xuất dữ liệu:** mọi lần xuất báo cáo CSV đều ghi vào `audit_logs`.

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    INB["1. Mo phieu sai lech (OPEN)"] --> VIEW["2. Xem anh Before/After/Overlay + Nhan vien"]
    VIEW --> REAUTH["3. Xac thuc lai (Re-Auth)"]
    REAUTH --> CHK{"Co tu duyet loi minh?"}
    CHK -->|"Co"| E304["Chan E304 (403)"]
    CHK -->|"Khong"| RES["4. Ghi bien ban + Mo khoa khay + Audit Log"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E302` | Chưa Re-Auth khi bấm giải tỏa | Bật hộp thoại nhập lại PIN/mật khẩu |
| `E304` | Cố tình tự duyệt lỗi chính mình | Từ chối `403`, yêu cầu Quản đốc khác |
| `E502` | Ảnh bằng chứng sai checksum SHA-256 | Không hiển thị ảnh giả, cảnh báo đỏ |

## 6. Cấu trúc File & Kiểm chứng
- `__init__.py` — khung thiết kế chờ triển khai ở Giai đoạn 4 ([LO_TRINH.md](../../../docs/LO_TRINH.md)).
