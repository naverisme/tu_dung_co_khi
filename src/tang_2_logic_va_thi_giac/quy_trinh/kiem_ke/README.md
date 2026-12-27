# Thành phần Con: Quy trình Kiểm kê Chu kỳ & Đột xuất (`src/tang_2_logic_va_thi_giac/quy_trinh/kiem_ke/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Đối chiếu số liệu trên sổ cái với thực tế trong từng khay một cách minh bạch, không cho phép âm thầm ghi đè xóa mất trách nhiệm thất thoát.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_2_logic_va_thi_giac/quy_trinh/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Lịch hoặc yêu cầu kiểm kê từ `SUPERVISOR`/`ADMIN`, phạm vi khay kiểm kê và ảnh/số đo thực tế.
- **Đầu ra:** Kết quả kiểm kê khớp (`PASS`) hoặc phiếu chênh lệch (`CYCLE_COUNT_VARIANCE`) đẩy sang xử lý sai lệch.

## 3. Logic Cốt lõi (Sơ khai)
1. Ghi nhận trạng thái `BEFORE` và `AFTER` ngay trong lượt kiểm kê để chặn việc rút/bù trộm lúc mở tủ.
2. Nếu khớp 100%: lưu giao dịch xác nhận mốc thời gian kiểm kê hợp lệ.
3. Nếu phát hiện thiếu/thừa: giữ nguyên số cũ, khóa khay và mở phiếu sai lệch để đối chứng có trách nhiệm.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Mở đợt kiểm kê + chọn khay"] --> B["Thu thực tế (ảnh / cân)"]
    B --> C["So khớp với sổ cái"]
    C --> D["PASS hoặc sinh phiếu lệch"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Phát hiện lệch tồn` | Số thực tế khác sổ cái khi kết thúc lượt kiểm kê | Khóa khay, không tự xóa nợ và mở phiếu `CYCLE_COUNT_VARIANCE` |
| `Khay đang có người mở` | Đang tồn tại phiên mượn/trả hoặc bảo trì | Từ chối mở kiểm kê (`E401`) cho tới khi phiên trước đóng sạch |

## 6. Điểm Mở để Bạn Quyết định
- Tần suất kiểm kê bắt buộc (cuối ca, hàng tuần, hay hàng tháng) cho từng nhóm dụng cụ?
- Khi có chênh lệch kiểm kê, bạn muốn khóa cứng khay ngay hay chỉ cảnh báo cho nhóm vật tư tiêu hao rẻ tiền?
- Có xuất biên bản kiểm kê tự động sang PDF/CSV gửi quản lý sau mỗi đợt không?
