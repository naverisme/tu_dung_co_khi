# Tầng 3 — Lưu trữ Dữ liệu & Bảo mật (`tang_3_du_lieu_bao_mat/`)

Chứa sổ cái dữ liệu quan hệ, kho lưu trữ profile khay có checksum, khung bảo mật/bằng chứng và test đi kèm. **Cấm import Tầng 1, Tầng 4 hoặc FastAPI.**

- `ledger.py` — Sổ cái `CustodyLedgerV2` dùng **1 file SQLite WAL duy nhất**.
- `profile_store.py` — Lưu trữ nguyên tử profile khay (`arrays.npz` + `profile.json` + SHA-256).
- `bao_mat/` — Khung mở rộng `users`, RBAC, `Argon2id`/`TOTP`, `Re-Auth`, `audit_logs` chuỗi băm SHA-256.
- `bang_chung/` — Khung mở rộng kho ảnh `BEFORE/AFTER/OVERLAY` ngoài đĩa & tự động dọn đĩa.
- `tests/` — `test_du_lieu_va_profile.py`.

Tài liệu: [CSDL & Phân quyền RBAC](../../docs/03_tang_3_du_lieu_bao_mat/csdl_va_phan_quyen.md) · [Bảng mã lỗi E1xx–E5xx](../../docs/03_tang_3_du_lieu_bao_mat/bang_ma_loi.md).
