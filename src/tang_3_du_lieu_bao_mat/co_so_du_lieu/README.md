# Đặc tả Cơ sở Dữ liệu Hợp nhất (`src/tang_3_du_lieu_bao_mat/co_so_du_lieu/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Định nghĩa **1 CSDL quan hệ SQLite WAL duy nhất** nối liền người dùng, khay/hốc, khóa phiên vận hành, sổ cái giao dịch, phiếu sai lệch, kho ảnh bằng chứng và nhật ký kiểm toán bất biến.
- **Ranh giới:** Chỉ cung cấp lược đồ thực thi (`schema_chuan.sql`) và hàm khởi tạo (`apply_standard_schema`); không chứa logic UI hay phần cứng.

## 2. Đặc tính & Sơ đồ Thực thể Quan hệ (ERD)
```mermaid
erDiagram
    USERS ||--o{ AUTH_SESSIONS : "tao"
    USERS ||--o{ ACTIVE_SESSIONS : "giu_khoa"
    USERS ||--o{ TRANSACTIONS : "thuc_hien"
    TRAYS ||--o{ TRAY_PROFILE_VERSIONS : "co_phien_ban"
    TRAYS ||--o{ POCKETS : "chua"
    TRAYS ||--o{ TRANSACTIONS : "ghi_nhan"
    TRAYS ||--o{ EVIDENCE_FILES : "gan_anh"
    TRANSACTIONS ||--o{ DISCREPANCIES : "sinh_phieu"
    USERS ||--o{ DISCREPANCIES : "giai_toa"
```

| Bảng | Khóa chính / Ràng buộc quan trọng | Chủ sở hữu ghi |
| :--- | :--- | :--- |
| `schema_migrations` | `version PRIMARY KEY` | Bootstrap |
| `users`, `auth_sessions` | `role CHECK IN ('OPERATOR','SUPERVISOR','ADMIN')`, `rfid_uid UNIQUE` | `bao_mat/` |
| `trays`, `tray_profile_versions` | `storage_mode IN ('SLOT_TRAY','BULK_BIN')`, `PRIMARY KEY (tray_id, version)` | `quy_trinh/` (W2 Setup) |
| `pockets` | `PRIMARY KEY (tray_id, pocket_id)`, `holder_user_id FK` | `ledger.py` (Custody) |
| `evidence_files` | `rel_path UNIQUE`, `retention_class IN ('PASS_30D','INCIDENT_180D','LEGAL_HOLD')` | `bang_chung/` |
| `active_sessions` | **`lock_id INTEGER PRIMARY KEY CHECK (lock_id = 1)`** (tối đa 1 phiên!) | `quy_trinh/` (W1 FSM) |
| `transactions` | **Append-Only Trigger** cấm `UPDATE`/`DELETE` | `ledger.py` |
| `discrepancies` | `status IN ('OPEN','RESOLVED')`, `severity IN ('BLOCK_ROTATION','ALERT_ONLY')` | `ledger.py` / W3 |
| `audit_logs` | Chuỗi băm `prev_hash → row_hash` + **Append-Only Trigger** | `bao_mat/` |

## 3. Logic Cốt lõi & Bản đồ Chuyển đổi (`ledger.py` hiện tại → `schema_chuan.sql` 24/7)
1. **Chống hỏng DB khi rút điện ngang trên thẻ nhớ Pi 4:** bắt buộc `PRAGMA synchronous = FULL` và `PRAGMA journal_mode = WAL`.
2. **Bảo toàn khóa ngoại tuyệt đối:** bắt buộc `PRAGMA foreign_keys = ON` trên mọi kết nối (SQLite mặc định tắt).
3. **Chống đua lệnh ở mức CSDL:** `lock_id CHECK (lock_id = 1)` đảm bảo không bao giờ tồn tại 2 phiên mở cửa song song.
4. **Chống tẩy xóa lịch sử kể cả với quyền Admin:** Trigger `RAISE(ABORT)` trên `transactions` và `audit_logs`.
5. **Trình tự ghi nguyên tử kết thúc phiên (`BEGIN IMMEDIATE`):** (a) `INSERT transactions`, (b) `UPDATE pockets`, (c) nếu lỗi thì `INSERT discrepancies`, (d) `INSERT audit_logs` chuỗi băm, (e) `DELETE active_sessions WHERE lock_id = 1` → `COMMIT`.

| Bảng hiện tại (`ledger.py`) | Bảng chuẩn 24/7 (`schema_chuan.sql`) | Ghi chú chuyển đổi (Giai đoạn 2) |
| :--- | :--- | :--- |
| `v2_trays` | `trays` + `tray_profile_versions` | Bổ sung `status` (`ACTIVE`/`LOCKED_DISCREPANCY`/`MAINTENANCE`) và phiên bản `vN` |
| `v2_pocket_states` (`IN_SLOT`/`BORROWED`) | `pockets` (`OCCUPIED`/`VACANT`/`UNKNOWN`/`HAZARD`) | Ánh xạ `IN_SLOT → OCCUPIED`, `BORROWED → VACANT`, thêm `holder_user_id FK` |
| `v2_transactions` | `transactions` + `evidence_files` | Tách `before_sha256`/`after_sha256` sang bảng `evidence_files`, thêm Trigger Append-Only |
| `v2_discrepancies` + `v2_resolutions` | `discrepancies` | Hợp nhất thêm `culprit_user_id`, `escalated_override`, `severity` |
| *(chưa có)* | `users`, `auth_sessions`, `active_sessions`, `audit_logs` | Thêm xác thực RBAC, khóa phiên đơn & chuỗi băm kiểm toán |

## 4. Quy trình Vận hành & Sao lưu 24/7
```mermaid
flowchart LR
    INIT["Khoi dong: apply_standard_schema()"] --> CHECK["POST: PRAGMA integrity_check"]
    CHECK --> RUN["Ghi giao dich trong 1 transaction (ACID)"]
    RUN --> CHKPT["Dinh ky: PRAGMA wal_checkpoint(TRUNCATE)"]
    CHKPT --> BKP["Online sqlite3.backup() + Kiem checksum"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E401` | Chèn phiên thứ 2 vào `active_sessions` | SQLite ném `IntegrityError` → từ chối phiên mới |
| `E502` | `UPDATE`/`DELETE` trên `transactions` hoặc `audit_logs` | Trigger `RAISE(ABORT)` chặn ngay lập tức |
| `E501` | File `-wal` phình lớn / đĩa gần đầy | Chạy `wal_checkpoint` + cảnh báo `/health/ready=503` |

## 6. Cấu trúc File & Kiểm chứng
- `schema_chuan.sql` — lược đồ SQLite đầy đủ đã thực thi kiểm thử thật.
- `__init__.py` — hàm `apply_standard_schema(conn)`.
- Kiểm thử tự động: `test_standard_database_schema_enforces_single_flight_and_append_only` trong [`../tests/test_du_lieu_va_profile.py`](../tests/test_du_lieu_va_profile.py).
- Tài liệu chi tiết: [csdl_va_phan_quyen.md](../../../docs/03_tang_3_du_lieu_bao_mat/csdl_va_phan_quyen.md).
- Đặc tả con mức phát triển: [`dac_ta_migration_va_backup_247.md`](dac_ta_migration_va_backup_247.md) (`TC-DB-01..06`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`luoc_do_va_nang_cap/`](luoc_do_va_nang_cap/README.md) — Quản lý lược đồ SQLite WAL và cơ chế nâng cấp phiên bản migration.
- [`so_cai_va_ton_kho/`](so_cai_va_ton_kho/README.md) — Ghi giao dịch bất biến và quản lý trạng thái tồn kho từng hốc.
- [`sao_luu_va_phuc_hoi/`](sao_luu_va_phuc_hoi/README.md) — Checkpoint WAL định kỳ, sao lưu trực tuyến và khôi phục có kiểm checksum.
