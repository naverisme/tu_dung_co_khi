# Thành phần Con: Quy trình Xử lý Ngoại lệ & Giải tỏa (`src/tang_2_logic_va_thi_giac/quy_trinh/xu_ly_sai_lech/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Quản lý minh bạch mọi sự cố lệch tồn, nghi vật giả, đổi tráo ngầm hoặc sập nguồn giữa phiên; bắt buộc có người chịu trách nhiệm giải tỏa.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_2_logic_va_thi_giac/quy_trinh/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Phiếu sai lệch mở (`OPEN`), ảnh bằng chứng đã xác minh checksum, tài khoản `SUPERVISOR`/`ADMIN` và ghi chú giải trình.
- **Đầu ra:** Biên bản giải tỏa vĩnh viễn, trạng thái khay được mở khóa và nhật ký kiểm toán bất biến.

## 3. Logic Cốt lõi (Sơ khai)
1. Khi có lỗi nghiêm trọng: lập tức khóa xoay khay và nâng hạng giữ ảnh bằng chứng để tránh bị xóa tự động.
2. Cấm người gây ra phiếu sai lệch tự duyệt giải tỏa lỗi của chính mình (`No Self-Approval`).
3. Mọi giải tỏa phải chọn đúng mã hành động (`ACCEPT_OBSERVED_STATE`, `KEEP_LEDGER_STATE`, `MARK_LOST`) kèm ghi chú không rỗng.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Sinh phiếu sai lệch OPEN"] --> B["Khóa khay + giữ ảnh sự cố"]
    B --> C["Quản đốc khác đối chiếu & Re-Auth"]
    C --> D["Ghi biên bản + mở khóa"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Tự duyệt lỗi mình` | Người xử lý trùng với `culprit_user_id` của phiếu | Chặn cứng `E304 (403)`, yêu cầu Quản đốc khác hoặc Admin duyệt |
| `Thiếu ghi chú / Re-Auth` | Gửi lệnh giải tỏa rỗng hoặc chưa xác thực lại | Từ chối (`400` / `E302`), giữ nguyên khóa khay |

## 6. Điểm Mở để Bạn Quyết định
- Nếu ca trực chỉ có 1 Quản đốc duy nhất và chính người đó gặp lỗi, bạn cho phép leo thang lên `ADMIN` hay mở khóa bằng chìa/mã dự phòng?
- Hạn thời gian tối đa (`SLA`) cảnh báo nếu một phiếu sai lệch bị treo chưa ai giải tỏa là bao nhiêu giờ?
- Mức lỗi nào chỉ cần cảnh báo (`ALERT_ONLY`) thay vì khóa xoay toàn khay (`BLOCK_ROTATION`)?
