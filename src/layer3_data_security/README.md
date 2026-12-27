# Tầng 3 — Lưu trữ Dữ liệu & Bảo mật (`layer3_data_security/`)

Chứa sổ cái dữ liệu quan hệ, kho lưu trữ profile khay có checksum, và khung mở rộng bảo mật RBAC + kho ảnh bằng chứng. **Cấm import Tầng 1, Tầng 4 hoặc FastAPI.**

## Cấu trúc thư mục
- [`ledger.py`](ledger.py) — Sổ cái `CustodyLedgerV2` dùng **1 file SQLite WAL duy nhất** (khay, trạng thái hốc, giao dịch, sai lệch, biên bản giải tỏa).
- [`profile_store.py`](profile_store.py) — Lưu trữ nguyên tử profile khay (`arrays.npz` + `profile.json` + SHA-256 checksum).
- [`security/`](security/) — Khung mở rộng bảng `users`, `Argon2id` PIN/Password, `TOTP` Admin, `Re-Auth`, `No Self-Approval` và `audit_logs` chuỗi băm SHA-256.
- [`evidence/`](evidence/) — Khung mở rộng kho ảnh `BEFORE/AFTER/OVERLAY` ngoài đĩa kèm chính sách tự dọn đĩa (`PASS_30D`, `INCIDENT_180D`, `LEGAL_HOLD`).

## Tài liệu liên quan
- [CSDL hợp nhất, RBAC & Kho bằng chứng](../../docs/software/03-data-and-security/database-and-rbac.md)
- [Bảng mã lỗi thống nhất E1xx–E5xx](../../docs/software/03-data-and-security/error-codes.md)
