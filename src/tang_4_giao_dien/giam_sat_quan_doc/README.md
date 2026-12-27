# Giao diện Giám sát Quản đốc (`giam_sat_quan_doc/`)

**Đối tượng:** `SUPERVISOR` — theo dõi tồn kho, xử lý sai lệch, giải tỏa khóa khay và kiểm toán.

- **Kênh mạng:** Web LAN nội bộ (HTTPS); thao tác mở tủ khẩn cấp bắt buộc có mặt tại tủ (`127.0.0.1`).
- **4 màn hình chính:**
  1. Hàng đợi sai lệch (`Discrepancy Inbox`) kèm ảnh đối chiếu `Before / After / Overlay`.
  2. Tồn kho & danh sách công nhân đang giữ đồ quá hạn.
  3. Lịch sử giao dịch bất biến (`transactions`).
  4. Xuất báo cáo CSV/PDF (có ghi vết người xuất).
- **Bảo mật:** `User + Password (Argon2id)` + **Re-Auth** trước khi giải tỏa + **cấm tự duyệt lỗi chính mình gây ra (`No Self-Approval`)**.
- **Trạng thái hiện tại:** khung chờ triển khai (Giai đoạn 4 trong [LO_TRINH.md](../../../docs/LO_TRINH.md)).
