# Thành phần Con: Kiểm toán Kiến trúc & Ranh giới Tầng (`src/dung_chung/kiem_toan_kien_truc/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Bảo đảm mã nguồn và tài liệu luôn giữ đúng cấu trúc 4 tầng không vòng lặp, không lẫn thị giác đồ vật với khuôn mặt và không tích tụ mã rác.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `dung_chung/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Toàn bộ cây `src/`, `docs/` và tệp `README.md` trong kho lưu trữ.
- **Đầu ra:** Báo cáo AST tĩnh (`../scripts/kiem_toan_ma_nguon.py`) và kết quả đạt/rớt của kiểm thử ranh giới.

## 3. Logic Cốt lõi (Sơ khai)
1. Cấm tầng thấp import ngược tầng cao và cấm import vòng giữa hai nhánh thị giác.
2. Kiểm tra tự động sự tồn tại của `README.md`, sơ đồ Mermaid và liên kết tương đối không gãy.
3. Quét cú pháp, trùng route, hàm trùng lặp, import thừa và module không được tham chiếu.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Thay đổi mã / tài liệu"] --> B["Quét AST tĩnh"]
    B --> C["Kiểm tra ranh giới import"]
    C --> D["Chốt PASS hoặc chặn merge"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Vi phạm ngược tầng` | Module tầng dưới import trực tiếp tầng trên hoặc `fastapi` | Đánh rớt `pytest`, buộc sửa qua hợp đồng dữ liệu ở tầng đúng |
| `Liên kết tài liệu gãy` | Đổi tên/xóa file nhưng quên cập nhật đường dẫn `.md` | Báo đúng dòng và file cần sửa trước khi commit |

## 6. Điểm Mở để Bạn Quyết định
- Bạn muốn tự động chạy bộ kiểm tra này qua GitHub Actions hay chỉ chạy cục bộ trước khi commit?
- Có bổ sung thêm linter/formatter thống nhất (`ruff`) vào quy trình kiểm toán hay giữ tối giản?
- Khi bạn bắt đầu code vào 49 thư mục con mới, ngưỡng kiểm tra module chưa tham chiếu sẽ xử lý thế nào?
