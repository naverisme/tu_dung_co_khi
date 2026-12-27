# Thành phần Con: Quy trình Quản lý Vòng đời Người dùng (`src/tang_2_logic_va_thi_giac/quy_trinh/quan_ly_nguoi_dung/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Quản lý toàn bộ vòng đời tài khoản nhân viên từ lúc vào xưởng đến lúc nghỉ việc mà vẫn giữ nguyên vẹn lịch sử truy vết giao dịch.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_2_logic_va_thi_giac/quy_trinh/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Lệnh từ `ADMIN`/`SUPERVISOR` đã `Re-Auth`, thông tin nhân viên, thẻ RFID và nhóm dụng cụ được phép.
- **Đầu ra:** Bản ghi `users` được cập nhật, phiên cũ bị thu hồi khi cần và dòng log kiểm toán không chứa bí mật.

## 3. Logic Cốt lõi (Sơ khai)
1. Cấm xóa cứng bản ghi người dùng để bảo toàn khóa ngoại lịch sử mượn/trả (`Zero Hard-Delete`).
2. Không cho phép hạ quyền hoặc khóa tài khoản `ADMIN` đang hoạt động duy nhất cuối cùng.
3. Trước khi cho nghỉ việc phải kiểm tra dụng cụ chưa trả; nếu đổi thẻ/reset PIN thì thu hồi ngay mọi phiên cũ.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Onboard / cấp thẻ"] --> B["Cập nhật quyền / tạm khóa"]
    B --> C["Kiểm nợ đồ trước nghỉ việc"]
    C --> D["Offboard + giữ lịch sử"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Trùng mã NV / thẻ` | Gán `employee_code` hoặc `rfid_uid` đã thuộc người khác | Từ chối (`409`), không ghi đè dữ liệu nhân viên cũ |
| `Còn nợ dụng cụ / Admin cuối` | Nghỉ việc khi chưa trả đồ hoặc khóa admin duy nhất | Chặn thao tác mặc định (`E304`), bắt buộc xử lý ngoại lệ có kiểm soát |

## 6. Điểm Mở để Bạn Quyết định
- Bạn có cho phép `SUPERVISOR` tự thêm mới công nhân (`OPERATOR`) hay chỉ duy nhất `ADMIN` mới được tạo?
- Thông tin nhân viên sẽ nhập tay tại tủ hay đồng bộ định kỳ từ file Excel/CSV nhân sự?
- Khi nhân viên nghỉ việc còn nợ đồ, chính sách công ty xử lý ra biên bản tự động hay khóa cứng không cho offboard?
