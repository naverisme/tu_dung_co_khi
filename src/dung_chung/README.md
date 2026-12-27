# Đặc tả Phân hệ Dùng chung (`src/dung_chung/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Cung cấp kiểu dữ liệu bất biến, bảng mã lỗi thống nhất (`E1xx–E5xx`), công cụ kiểm toán mã nguồn và kiểm thử tự động khóa ranh giới kiến trúc cho cả 4 tầng.
- **Ranh giới:** **Cấm** import bất kỳ tầng nào (`tang_1..tang_4`), `fastapi`, hoặc `starlette`.

## 2. Đặc tính & Hợp đồng Dữ liệu
- Mọi bản tin đi qua biên giới giữa các tầng bắt buộc là `@dataclass(frozen=True)` hoặc `Enum` (không truyền `dict` tự do).
- Các hợp đồng chính trong [`types.py`](types.py): `StorageMode`, `PocketState`, `ReconciliationStatus`, `CameraCalibration`, `FiducialSpec`, `RectificationResult`, `PocketSpec`, `PocketMaskCache`, `MaterialReference`, `TrayProfileV2`, `TrayInspectionV2`, `StaticPocketDiff`, `LoadCellReading`, `TransactionRequestV2`, `ReconciliationDecisionV2`.
- Dải mã lỗi chuẩn trong [`error_codes.py`](error_codes.py): `E1xx` (Thị giác), `E2xx` (PLC/Phần cứng), `E3xx` (Bảo mật/RBAC), `E4xx` (Quy trình FSM), `E5xx` (Lưu trữ/Ops).

## 3. Logic Cốt lõi
1. **Bất biến dữ liệu (Immutability):** Ngăn một tầng vô tình sửa đổi kết quả đo đạc của tầng khác trong bộ nhớ.
2. **Kiểm toán tĩnh bằng AST:** `scripts/kiem_toan_ma_nguon.py` quét toàn bộ `src/` phát hiện lỗi cú pháp, trùng route, hàm trùng, import thừa và module không tham chiếu.
3. **Khóa tự động kiến trúc:** `tests/test_ranh_gioi_kien_truc.py` chặn import chéo ngược tầng, chặn `thi_giac_do_vat/` gọi `thi_giac_khuon_mat/`, và đảm bảo `100%` thư mục có đặc tả đầy đủ.

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    DEF["types.py + error_codes.py"] --> ALL["4 Tang (T1..T4) dung chung hop dong"]
    ALL --> AUDIT["kiem_toan_ma_nguon.py (AST Scan)"]
    ALL --> FIT["test_ranh_gioi_kien_truc.py (CI / pytest)"]
    AUDIT --> OK["PASS: 0 loi / 0 import nguoc tang"]
    FIT --> OK
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E1xx–E5xx` | Định nghĩa sai mã lỗi hoặc thiếu trường bắt buộc | Chặn ngay lúc khởi tạo / kiểm thử |
| `FAIL` (AST) | Module tầng dưới import ngược tầng trên | `pytest` báo lỗi đỏ, chặn phát hành |
| `ImportError` | Tránh đặt script cùng thư mục `types.py` | Để script trong `scripts/` tránh che thư viện chuẩn Python |

## 6. Cấu trúc File & Kiểm chứng
- `types.py`, `error_codes.py`, `__init__.py`
- `scripts/kiem_toan_ma_nguon.py` — chạy `python src/dung_chung/scripts/kiem_toan_ma_nguon.py`.
- `tests/test_ranh_gioi_kien_truc.py` — chạy `python -m pytest src/dung_chung/tests/ -q`.
- Đặc tả con mức phát triển: [`dac_ta_chuan_hop_dong_va_kiem_toan.md`](dac_ta_chuan_hop_dong_va_kiem_toan.md) (`TC-COM-01..06`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`hop_dong_du_lieu/`](hop_dong_du_lieu/README.md) — Khung dữ liệu bất biến truyền qua biên giới 4 tầng.
- [`ma_loi_he_thong/`](ma_loi_he_thong/README.md) — Bảng mã lỗi chuẩn hóa `E1xx–E5xx` và mức độ nghiêm trọng.
- [`kiem_toan_kien_truc/`](kiem_toan_kien_truc/README.md) — Quy ước đặt tên, khóa ranh giới tầng và kiểm tra tự động.
