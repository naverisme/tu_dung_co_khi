# Đặc tả Tầng 3 — Lưu trữ Dữ liệu, Bảo mật & Bằng chứng (`src/tang_3_du_lieu_bao_mat/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Bảo toàn chuỗi truy vết trách nhiệm (**Chain of Custody**) bằng **1 CSDL SQLite WAL duy nhất**, phân quyền RBAC nghiêm ngặt và kho ảnh bằng chứng kiểm toán có SHA-256.
- **Ranh giới:** **Cấm** import Tầng 1 (`tang_1_phan_cung`), Tầng 4 (`tang_4_giao_dien`) hoặc `fastapi`.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **Nguyên tắc 1 CSDL quan hệ duy nhất:** tuyệt đối không tách rời DB người dùng và DB đồ vật.
- **Cấu hình SQLite 24/7:** `journal_mode=WAL`, `synchronous=FULL`, `foreign_keys=ON`, `busy_timeout=5000`.
- **Profile lưu trữ nguyên tử:** `arrays.npz` + `profile.json` + SHA-256 checksum (`profile_store.py`).

## 3. Logic Cốt lõi
1. **Chủ sở hữu bảng đơn nhất (Single Table Ownership):** mỗi bảng chỉ đúng 1 phân hệ được ghi.
2. **Bất biến ở mức CSDL:** SQLite Trigger chặn cứng `UPDATE`/`DELETE` trên `transactions` và `audit_logs`.
3. **Không nhét ảnh vào DB:** ảnh nằm ngoài đĩa theo ngày, DB chỉ lưu `rel_path` + `sha256` + `retention_class`.

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    TX["Ket qua giao dich tu Tang 2"] --> DB["co_so_du_lieu/ (1 SQLite WAL FULL)"]
    TX --> SEC["bao_mat/ (Kiem quyen + Audit chuoi bam)"]
    TX --> EV["bang_chung/ (Luu anh SHA-256 + Don dia)"]
    TX --> PR["profile_store.py (arrays.npz + checksum)"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E301–E304` | Lỗi xác thực / thiếu Re-Auth / `Local-Only` / tự duyệt lỗi | Từ chối ngay, ghi vết `audit_logs` |
| `E501` | Đầy đĩa (`> 80%`) | Dọn ảnh `PASS_30D` cũ nhất, báo `/health/ready=503` nếu `< 10%` |
| `E502` | Sai checksum ảnh / profile / chuỗi băm | Khóa fail-closed, từ chối nạp dữ liệu bị sửa lén |

## 6. Cấu trúc File & Kiểm chứng
- [`co_so_du_lieu/`](co_so_du_lieu/README.md) · [`bao_mat/`](bao_mat/README.md) · [`bang_chung/`](bang_chung/README.md)
- `ledger.py` · `profile_store.py` · `tests/test_du_lieu_va_profile.py`
- Chạy test: `python -m pytest src/tang_3_du_lieu_bao_mat/ -q`.
