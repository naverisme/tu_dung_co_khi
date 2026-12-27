# Đặc tả con: Lưu trữ Nguyên tử, Kiểm tra Toàn vẹn & Dọn Đĩa Bằng chứng (`bang_chung/`)

> Thiết kế mức cài đặt cho vòng đời ảnh bằng chứng ngoài đĩa trên thẻ nhớ Raspberry Pi 4, bổ sung cho [`README.md`](README.md), [`schema_chuan.sql`](../co_so_du_lieu/schema_chuan.sql) và [`dac_ta_migration_va_backup_247.md`](../co_so_du_lieu/dac_ta_migration_va_backup_247.md).

---

## 1. Quy ước Đường dẫn & Ghi Nguyên tử

- **Cấu trúc phân cấp theo ngày (chống suy giảm hiệu năng thư mục lớn trên ext4):**
  - `<runtime_dir>/evidence/YYYY/MM/DD/<tray_id>/<evidence_id>.jpg`
- **Ghi nguyên tử 4 bước (`Atomic Save`):**
  1. Mã hóa JPEG chất lượng `85` (hoặc PNG cho `SETUP_CALIB`).
  2. Ghi ra `<evidence_id>.jpg.tmp` trong cùng thư mục (đảm bảo cùng filesystem).
  3. `f.flush()` + `os.fsync(f.fileno())` → `os.replace(tmp_path, final_path)` + `fsync` thư mục cha.
  4. Tính `sha256` trên đúng byte đã ghi và chèn vào bảng `evidence_files` (`purged_at_utc = NULL`).

---

## 2. Quy trình Dọn Đĩa Tự động & Đối soát File Mồ côi

```mermaid
flowchart TD
    JOB["Job dinh ky moi 15 phut (hoac khi disk > 80%)"] --> TMP["1. Quet va xoa file *.tmp cu hon 10 phut"]
    TMP --> CHK{"Dung luong da dung > 80%?"}
    CHK -->|"Khong"| ORPH["3. Doi soat file mo coi / DB mat file"]
    CHK -->|"Co"| SEL["2. Chon 100 anh PASS_30D cu nhat (bo qua INCIDENT/LEGAL_HOLD/OPEN)"]
    SEL --> DEL["Xoa file tren dia -> UPDATE evidence_files SET purged_at_utc = now"]
    DEL --> LOOP{"Van < 15% trong?"}
    LOOP -->|"Co & con PASS_30D"| SEL
    LOOP -->|"Van < 10% trong"| E501["Tra /health/ready=503 (E501), chan phien moi"]
    LOOP -->|"Khong"| ORPH
    ORPH --> LOG["Ghi bao cao lech vao audit_logs (neu co)"]
```

- **Chuyển hạng bảo lưu (`Retention Promotion`):**
  - Khi giao dịch sinh `discrepancies`: cập nhật `PASS_30D → INCIDENT_180D` trong cùng `BEGIN IMMEDIATE` với giao dịch.
  - Khi Quản đốc/Admin bật khóa pháp lý (`LEGAL_HOLD`): yêu cầu `Re-Auth (60s)` + `reason_note` — từ thời điểm đó **không** job tự động nào được phép xóa.
  - **Không bao giờ hạ cấp tự động** `LEGAL_HOLD → PASS_30D`.

---

## 3. Giả mã Đọc Ảnh Có Xác minh & Đối soát

```text
ham read_verified_evidence(evidence_id):
  row = SELECT rel_path, sha256, purged_at_utc FROM evidence_files WHERE evidence_id = ?
  neu row is None: return Err("NOT_FOUND")
  neu row.purged_at_utc is not None: return Err("PURGED_BY_RETENTION_POLICY")
  path = safe_join(EVIDENCE_ROOT, row.rel_path)     # Chan path traversal '../'
  neu not path.is_file():
    ghi audit_logs(action="EVIDENCE_FILE_MISSING", target=evidence_id)
    return Err("E502")
  raw = path.read_bytes()
  neu sha256_hex(raw) != row.sha256:
    ghi audit_logs(action="EVIDENCE_CHECKSUM_MISMATCH", target=evidence_id)
    return Err("E502")
  return Ok(raw)
```

---

## 4. Bảng Xử lý Lỗi

| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E501` | Đĩa trống `< 10%` sau khi đã dọn hết `PASS_30D` | Trả `/health/ready=503`, chặn mở phiên mượn/trả mới |
| `E502` | File ảnh bị mất hoặc SHA-256 trên đĩa khác `evidence_files` | Từ chối hiển thị ảnh, ghi cảnh báo đỏ vào `audit_logs` |
| `400` (`PATH_TRAVERSAL`) | `rel_path` chứa `..` hoặc symlink ra ngoài `EVIDENCE_ROOT` | Chặn tuyệt đối trước khi mở file |

---

## 5. Ma trận Kiểm thử Nghiệm thu (`TC-EV-*`)

| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-EV-01` | Lưu ảnh thành công rồi đọc lại qua `read_verified_evidence` | Không sót file `.tmp`, `sha256` khớp 100% byte |
| `TC-EV-02` | Sửa lén 1 byte trong file `.jpg` trên đĩa | Trả lỗi `E502`, ghi `EVIDENCE_CHECKSUM_MISMATCH` vào `audit_logs` |
| `TC-EV-03` | Mô phỏng đĩa `> 80%` với 50 ảnh `PASS_30D` và 10 ảnh `INCIDENT_180D` | Chỉ xóa ảnh `PASS_30D` cũ nhất; giữ nguyên 100% ảnh `INCIDENT_180D` |
| `TC-EV-04` | Ảnh `PASS_30D` nhưng có `discrepancies.status='OPEN'` tham chiếu tới | Truy vấn dọn đĩa loại trừ tuyệt đối ảnh này |
| `TC-EV-05` | Chạy job dọn sau khi sập nguồn để lại file `.tmp` cũ `> 10 phút` | Xóa sạch file `.tmp` mồ côi, không động vào `.jpg` hợp lệ |
| `TC-EV-06` | `rel_path = "../../custody.db"` | Bị chặn `PATH_TRAVERSAL`, không đọc được file ngoài `EVIDENCE_ROOT` |
