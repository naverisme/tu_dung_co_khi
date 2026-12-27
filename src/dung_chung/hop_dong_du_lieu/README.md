# Thành phần Con: Hợp đồng Dữ liệu Bất biến (`src/dung_chung/hop_dong_du_lieu/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Định nghĩa các kiểu dữ liệu chuẩn (`dataclass(frozen=True)`, `Enum`) dùng chung giữa Tầng 1–4 để chặn việc truyền `dict` tự do và chống sửa ngầm dữ liệu giữa các tầng.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `dung_chung/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Định nghĩa trường nghiệp vụ, đơn vị đo (`px`, `mm`, `g`, `ms`) và trạng thái chuẩn từ 4 tầng.
- **Đầu ra:** Các lớp hợp đồng bất biến (tham chiếu hiện tại ở `../types.py`) và quy tắc tương thích ngược.

## 3. Logic Cốt lõi (Sơ khai)
1. Mọi bản tin đi qua biên giới giữa hai tầng phải đóng gói thành kiểu bất biến (`frozen=True`).
2. Không để hợp đồng dữ liệu chứa logic I/O, truy vấn SQL, hay import ngược lên các tầng cao.
3. Khi mở rộng trường mới cho hồ sơ khay đã lưu trên đĩa, luôn đặt giá trị mặc định an toàn để giữ tương thích.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Yêu cầu đổi cấu trúc"] --> B["Khai báo dataclass / Enum"]
    B --> C["Export qua __init__.py"]
    C --> D["Kiểm thử tương thích 4 tầng"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Sai kiểu dữ liệu` | Thiếu trường bắt buộc hoặc sai `Enum` khi khởi tạo | Chặn ngay lúc chạy bằng ngoại lệ kiểm tra kiểu, không cho đi tiếp |
| `Phá tương thích cũ` | Đổi tên/xóa trường đã lưu trong profile hoặc DB | Dừng ghép mã, buộc thêm trường mặc định hoặc bước chuyển đổi |

## 6. Điểm Mở để Bạn Quyết định
- Bạn muốn giữ toàn bộ hợp đồng tập trung trong `types.py` hay tách riêng thành nhiều file theo từng tầng?
- Có áp dụng kiểm tra nghiêm ngặt bằng `mypy` hoặc `pydantic` ở biên giao tiếp ngoài hay giữ thuần Python `dataclass`?
- Quy ước đánh số phiên bản schema JSON (`schema_version`) cho các file trao đổi sẽ tăng như thế nào?
