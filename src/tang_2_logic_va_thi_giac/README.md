# Đặc tả Tầng 2 — Logic Vận hành & Thị giác (`src/tang_2_logic_va_thi_giac/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Điều phối toàn bộ quy trình nghiệp vụ tủ, kiểm định thị giác (tách riêng đồ vật và khuôn mặt), và đối soát bảo toàn 3 chiều (`Sổ cái ↔ Trước ↔ Sau`).
- **Ranh giới:** `thi_giac_do_vat/` và `thi_giac_khuon_mat/` **cấm import chéo nhau**, đồng thời cấm import Tầng 1, Tầng 3, Tầng 4 hay `fastapi`. Chỉ `service.py` (và `quy_trinh/` sau này) được gọi `tang_3_du_lieu_bao_mat.ledger`.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **Đầu vào:** `TransactionRequestV2` (khay, nhân viên, ảnh `BEFORE`, ảnh `AFTER`, trạng thái cửa/tia quang), `TrayProfileV2`, `LoadCellReading`.
- **Đầu ra:** `ReconciliationDecisionV2` bất biến (`status`, `observed_borrowed`, `observed_returned`, `pre_open_discrepancies`, `undeclared_swaps`, `spoof_pockets`, `hazard_pockets`, `fod_count`, `carousel_rotation_allowed`, `ledger_committed`, `reasons`, `elapsed_ms`).

## 3. Logic Cốt lõi
1. **Thứ bậc quyền phủ quyết an toàn:** Hình học Tầng 1 (`HAZARD/FOD/REVIEW`) luôn đè lên AI Vật liệu Tầng 2 (`MATERIAL_SPOOF_SUSPECTED`) và ý muốn người dùng.
2. **Bảo toàn 3 chiều:** đối chiếu đồng thời `Ledger ↔ Before ↔ After` thay vì tin mỗi ảnh sau cùng.
3. **Tách biệt tài nguyên trên Pi 4:** `thi_giac_khuon_mat/` chỉ chạy tuần tự lúc cửa đóng; không bao giờ chạy song song với `thi_giac_do_vat/`.

## 4. Quy trình Hoạt động
```mermaid
flowchart TB
    REQ["TransactionRequestV2 (BEFORE + AFTER)"] --> OBJ["thi_giac_do_vat/ (Hinh hoc T1 + Vat lieu T2)"]
    REQ --> FACE["thi_giac_khuon_mat/ (Tuy chon, chay rieng luc cua dong)"]
    OBJ --> REC["reconciliation.py (Doi soat bao toan 3 chieu)"]
    REC --> SVC["service.py (QuantityControlServiceV2)"]
    SVC --> DB["Ghi so cai Tang 3 & Tra quyen xoay PLC"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E103` | `PRE_OPEN_DISCREPANCY` / `UNDECLARED_SWAP` / `MATERIAL_SPOOF` | Tạo phiếu sai lệch, không tự cho sửa kín |
| `E104` | `MECHANICAL_HAZARD` / `FOD_DETECTED` | **Khóa xoay PLC (`0`)**, cho sửa `≤ 2` lượt |
| `E105` | Ảnh mờ / mất AprilTag / cân lơ lửng | Chạy `Retry-Once`; vẫn lỗi thì khóa khay |

## 6. Cấu trúc File & Kiểm chứng
- [`thi_giac_do_vat/`](thi_giac_do_vat/README.md) · [`thi_giac_khuon_mat/`](thi_giac_khuon_mat/README.md) · [`quy_trinh/`](quy_trinh/README.md)
- `reconciliation.py` · `service.py`
- Chạy test: `python -m pytest src/tang_2_logic_va_thi_giac/ -q`.
