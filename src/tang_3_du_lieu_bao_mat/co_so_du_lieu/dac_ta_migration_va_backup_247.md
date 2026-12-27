# Đặc tả con: Migration Schema, Backup Online & Restore An toàn (`co_so_du_lieu/`)

> Thiết kế chi tiết để nâng cấp không mất dữ liệu từ `ledger.py` hiện tại lên [`schema_chuan.sql`](schema_chuan.sql) và vận hành SQLite WAL 24/7 trên thẻ nhớ Pi 4.

---

## 1. Động cơ Migration Tiến một chiều (`Forward-Only Migrations`)
1. Mỗi file SQL đặt tên `0001_khoi_tao.sql`, `0002_bo_sung_chi_muc.sql`... kèm `sha256` ghi vào `schema_migrations(version, applied_at_utc, checksum)`.
2. Khi khởi động (`POST`), so sánh checksum của mọi phiên bản đã chạy: nếu lệch → dừng ngay (`E502`), tuyệt đối không chạy tiếp trên schema bị sửa tay.
3. Mỗi migration chạy trọn trong **1 transaction duy nhất**; trước khi chạy bản mới luôn tự tạo 1 bản sao lưu `pre_migrate_v<N>.sqlite3`.

## 2. Chuyển đổi Không mất dữ liệu từ `v2_*` sang `schema_chuan.sql`
```text
1. Backup file DB cu -> pre_migrate_v2_to_v3.sqlite3 + PRAGMA integrity_check
2. Khoi tao bang chuan bang apply_standard_schema(conn)
3. Tao user mac dinh MIGRATION_LEGACY (role='OPERATOR', is_active=0) cho ban ghi cu khong co user_id
4. Copy v2_trays -> trays (storage_mode='SLOT_TRAY'|'BULK_BIN', status='ACTIVE')
5. Copy v2_pocket_states -> pockets:
     'IN_SLOT'  -> 'OCCUPIED'
     'BORROWED' -> 'VACANT'
6. Copy v2_transactions -> transactions + tach before_sha256/after_sha256 sang evidence_files
7. Copy v2_discrepancies LEFT JOIN v2_resolutions -> discrepancies (giu nguyen trang thai OPEN/RESOLVED)
8. Kiem tra so dong truoc == sau; neu khop ghi schema_migrations(version=2) -> COMMIT
```

## 3. Lịch trình Bảo trì 24/7 (`systemd timer`)
| Tác vụ | Chu kỳ | Lệnh thực thi | Mục tiêu an toàn |
| :--- | :---: | :--- | :--- |
| **WAL Checkpoint** | Mỗi `6 giờ` (và khi `UPS_POWER_FAIL`) | `PRAGMA wal_checkpoint(TRUNCATE);` | Không cho file `-wal` phình vượt `32 MB` |
| **Online Backup** | Mỗi `24 giờ` (02:00) | `src_conn.backup(dst_conn)` → `PRAGMA integrity_check` | Giữ `7` bản ngày + `4` bản tuần; **cấm** dùng `cp` trực tiếp file `.db` đang chạy! |
| **Kiểm chuỗi băm** | Mỗi `POST` và mỗi `24 giờ` | `verify_chain()` trên `audit_logs` | Phát hiện ngay nếu thẻ nhớ bị lỗi bit hoặc sửa lén |

## 4. Quy trình Khôi phục (`Restore DB`)
- Chỉ `ADMIN` (bắt buộc `TOTP + Re-Auth`), đưa tủ vào `MAINTENANCE_MODE` toàn hệ thống.
- Kiểm tra file backup bằng `PRAGMA integrity_check` + `verify_chain()` trước khi ghi đè; giữ lại bản lỗi `broken_<ts>.sqlite3` để điều tra rồi mới `os.replace()`.

## 5. Ma trận Kiểm thử Nghiệm thu (`TC-DB-*`)
| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-DB-01` | Chạy `apply_standard_schema` `2` lần liên tiếp | Idempotent, `0` lỗi |
| `TC-DB-02` | Sửa `1` ký tự file migration đã chạy | `POST` dừng ngay, báo `E502` |
| `TC-DB-03` | Migration DB mẫu `v2_*` có `20` giao dịch + `3` phiếu `OPEN` | Đủ `20` dòng `transactions`, `3` phiếu `OPEN`, `0` mất dữ liệu |
| `TC-DB-04` | Chạy `sqlite3.backup()` khi có giao dịch ghi đồng thời | File backup qua `PRAGMA integrity_check == "ok"` |
| `TC-DB-05` | Thử `UPDATE`/`DELETE` trên `transactions` hoặc `audit_logs` | Trigger `RAISE(ABORT)` chặn cứng |
| `TC-DB-06` | `Restore` file `.sqlite3` bị cắt hỏng giữa chừng | Từ chối khôi phục, DB đang chạy giữ nguyên |
