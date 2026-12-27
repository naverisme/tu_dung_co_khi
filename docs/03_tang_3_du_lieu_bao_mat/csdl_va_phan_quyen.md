# Tầng 3 — Cơ sở Dữ liệu Hợp nhất, Phân quyền & Kho Bằng chứng

- **Lược đồ SQL thực thi được & ERD:** [`src/tang_3_du_lieu_bao_mat/co_so_du_lieu/schema_chuan.sql`](../../src/tang_3_du_lieu_bao_mat/co_so_du_lieu/schema_chuan.sql) · [README.md](../../src/tang_3_du_lieu_bao_mat/co_so_du_lieu/README.md)

## 1. Nguyên tắc "1 CSDL Quan hệ Duy nhất" (SQLite WAL)

Tuyệt đối **không tách rời** `CSDL đồ vật` và `CSDL người dùng` thành 2 file độc lập. Toàn bộ chuỗi truy vết trách nhiệm (*Ai mượn món nào, lúc nào, ảnh nào, quản đốc nào giải tỏa*) nằm trong **1 file SQLite duy nhất** để đảm bảo khóa ngoại và tính nguyên tử (ACID) khi mất điện ngang.

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = FULL;   -- Bắt buộc trên thẻ nhớ Pi 4 để chống hỏng DB khi sập nguồn
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 5000;
PRAGMA temp_store = MEMORY;
```

### Tám nhóm bảng chính & Chủ sở hữu ghi đơn nhất (Single Table Ownership)

| Nhóm bảng | Vai trò cốt lõi | Phân hệ duy nhất được ghi |
| :--- | :--- | :--- |
| `schema_migrations` | Kiểm soát phiên bản cấu trúc DB | `Database Bootstrap` |
| `users`, `auth_sessions` | Tài khoản, vai trò, RFID UID, hash `Argon2id` PIN/Pass, TOTP Admin, khóa brute-force | `Identity` |
| `trays`, `tray_profile_versions` | Danh mục khay, trạng thái (`ACTIVE`/`LOCKED_DISCREPANCY`/`MAINTENANCE`), phiên bản `v1, v2...` | `W2 Setup` *(cờ khóa do `Custody`)* |
| `pockets` | Từng hốc/ô dụng cụ, số lượng, `holder_user_id`, trọng lượng đơn vị (`BULK_BIN`) | `Custody` |
| `evidence_files` | Đường dẫn tương đối ảnh ngoài đĩa, SHA-256, `retention_class` (`PASS_30D`, `INCIDENT_180D`, `LEGAL_HOLD`) | `Evidence Store` |
| `active_sessions` (`lock_id = 1`) | Khóa **Single-Flight Lock** ở mức DB — tối đa 1 phiên mở tủ toàn hệ thống | `W1 Session FSM` |
| `transactions` | Sổ cái giao dịch **Append-Only** (Trigger SQLite cấm `UPDATE`/`DELETE`) | `Custody` |
| `discrepancies`, `audit_logs` | Phiếu sai lệch/giải tỏa + Nhật ký kiểm toán **chuỗi băm SHA-256** (`prev_hash → row_hash`) + Trigger cấm sửa/xóa | `Audit Spine` |

### Trigger bảo vệ bất biến bắt buộc
```sql
CREATE TRIGGER trg_transactions_no_update BEFORE UPDATE ON transactions
BEGIN SELECT RAISE(ABORT, 'APPEND_ONLY_TABLE_TRANSACTIONS'); END;
CREATE TRIGGER trg_transactions_no_delete BEFORE DELETE ON transactions
BEGIN SELECT RAISE(ABORT, 'APPEND_ONLY_TABLE_TRANSACTIONS'); END;

CREATE TRIGGER trg_audit_no_update BEFORE UPDATE ON audit_logs
BEGIN SELECT RAISE(ABORT, 'APPEND_ONLY_TABLE_AUDIT'); END;
CREATE TRIGGER trg_audit_no_delete BEFORE DELETE ON audit_logs
BEGIN SELECT RAISE(ABORT, 'APPEND_ONLY_TABLE_AUDIT'); END;
```

---

## 2. Ma trận Phân quyền & Bảo mật 4 Vai trò (RBAC)

> **Lưu ý:** Ẩn nút trên giao diện **không phải** là bảo mật. Mọi luật dưới đây phải được cưỡng chế cứng tại lớp Gatekeeper/Backend trước khi gọi xuống Domain.

| Tiêu chí | `OPERATOR` | `SUPERVISOR` | `ADMIN / ENGINEER` | `SYSTEM 24/7` |
| :--- | :--- | :--- | :--- | :--- |
| **Giao diện** | Màn hình tại tủ | Giám sát & Sai lệch | Setup, I/O Diag & Ops | Không có UI (`/health/*`) |
| **Mạng được phép** | **Chỉ Local (`127.0.0.1` / Native)** | LAN nội bộ (HTTPS); mở tủ khẩn phải tại tủ | Admin VLAN / IP allowlist | Local socket / Loopback |
| **Xác thực** | RFID + PIN *(sai 5 lần khóa 5 phút)* | User + Password (`Argon2id`) + **Re-Auth** | Password + **TOTP offline** + **Re-Auth** | User Linux riêng (non-root) |
| **Timeout phiên** | `30–45s` / Tự thoát khi đóng cửa | `15 phút` | `10 phút` | Chạy nền (`systemd`) |
| **Mở cửa / Xoay khay** | Theo nhóm đồ được cấp | Chỉ khi kiểm tra vật lý tại tủ | Chỉ trong `MAINTENANCE_MODE` | Chỉ khóa an toàn khi lỗi cứng |
| **Giải tỏa sai lệch** | Không | Có (**Cấm tự duyệt lỗi của mình**) | Xem / hỗ trợ kỹ thuật | Tự tạo phiếu khi Vision lỗi |
| **Xóa lịch sử / Audit** | **CẤM** | **CẤM** | **CẤM** | Chỉ dọn ảnh `PASS_30D` khi đầy đĩa |

---

## 3. Kho Bằng chứng Ảnh (`Evidence Store`) & Tự dọn đĩa

- **Không lưu nhị phân ảnh vào SQLite** (tránh phình DB và hỏng backup). Ảnh lưu ngoài đĩa theo cấu trúc `YYYY/MM/DD/<tray_id>/<evidence_id>.jpg`, DB chỉ lưu đường dẫn tương đối + `sha256` + `size_bytes`.
- **Chính sách xoay vòng 24/7:**
  - Khi dung lượng trống `< 20%` (dùng `> 80%`), tác vụ nền tự xóa ảnh `PASS_30D` cũ nhất trước.
  - **Khóa cứng tuyệt đối:** không bao giờ tự xóa ảnh thuộc `INCIDENT_180D` hoặc `LEGAL_HOLD` đang gắn với phiếu `discrepancies.status == 'OPEN'`.
