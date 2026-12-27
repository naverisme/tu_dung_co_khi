# Đặc tả Kho Ảnh Bằng chứng & Xoay vòng Đĩa (`src/tang_3_du_lieu_bao_mat/bang_chung/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Quản lý lưu trữ ảnh `BEFORE`, `AFTER`, `OVERLAY`, `SETUP_CALIB`, `DRY_RUN` ngoài ổ đĩa kèm mã băm SHA-256 và chính sách tự dọn đĩa để Pi 4 chạy 24/7 không bao giờ chết vì đầy thẻ nhớ.
- **Ranh giới:** Không lưu nhị phân ảnh trong SQLite; chỉ ghi metadata (`rel_path`, `sha256`, `size_bytes`, `retention_class`) vào bảng `evidence_files`.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **Cấu trúc đường dẫn:** `evidence/YYYY/MM/DD/<tray_id>/<evidence_id>.jpg` (chống quá tải 1 thư mục).
- **3 hạng lưu trữ (`retention_class`):**
  - `PASS_30D` — giao dịch bình thường, giữ 30 ngày, **ưu tiên xóa cũ nhất trước khi đĩa `> 80%`**.
  - `INCIDENT_180D` — giao dịch có sai lệch/lỗi, giữ tối thiểu 180 ngày.
  - `LEGAL_HOLD` — khóa vĩnh viễn cho sự cố đang điều tra.

## 3. Logic Cốt lõi, Ngân sách Dung lượng 24/7 & Truy vấn Dọn đĩa
1. **Ghi nguyên tử + Checksum:** ghi ra `<id>.tmp` → `f.flush()` + `os.fsync()` → `os.replace()` sang `.jpg` → lưu SHA-256 vào `evidence_files`.
2. **Ngân sách đĩa ước tính trên thẻ nhớ Pi 4 (`800×400` JPEG chất lượng 85):** `~40 KB/ảnh × 3 ảnh (BEFORE/AFTER/OVERLAY) ≈ 120 KB/giao dịch`. Với `200 giao dịch/ngày` → `24 MB/ngày ≈ 720 MB / 30 ngày` (hoàn toàn vừa vặn trên thẻ 32–64 GB).
3. **Xác minh trước khi hiển thị:** khi Quản đốc mở ảnh kiểm tra, kiểm tra lại SHA-256 trên đĩa trước khi trả về.
4. **Truy vấn chọn ảnh được phép dọn khi đĩa `> 80%` (khóa cứng ảnh sự cố):**
```sql
SELECT e.evidence_id, e.rel_path
FROM evidence_files e
WHERE e.retention_class = 'PASS_30D'
  AND e.purged_at_utc IS NULL
  AND NOT EXISTS (
      SELECT 1 FROM transactions t
      JOIN discrepancies d ON d.tx_id = t.tx_id
      WHERE d.status = 'OPEN'
        AND (t.before_evidence_id = e.evidence_id
             OR t.after_evidence_id = e.evidence_id
             OR t.overlay_evidence_id = e.evidence_id)
  )
ORDER BY e.created_at_utc ASC
LIMIT 100;
```

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    IMG["Khung hinh + SHA-256"] --> SAVE["Ghi file tam -> rename nguyen tu"]
    SAVE --> DB["Luu metadata + retention_class"]
    DISK{"Dia dung > 80%?"} -->|"Co"| PURGE["Xoa anh PASS_30D cu nhat (Bo qua INCIDENT/OPEN)"]
    DISK -->|"Khong"| IDLE["Giu nguyen"]
    PURGE --> WARN{"Van < 10% trong?"}
    WARN -->|"Co"| E501["Bao E501 tren /health/ready=503"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E501` | Dung lượng đĩa trống `< 10%` | Chặn mở phiên mới, trả `/health/ready=503` |
| `E502` | File ảnh bị mất hoặc sai SHA-256 | Từ chối hiển thị, ghi cảnh báo nghiêm trọng vào `audit_logs` |

## 6. Cấu trúc File & Kiểm chứng
- `__init__.py` — khung mở rộng cho Giai đoạn 2 ([LO_TRINH.md](../../../docs/LO_TRINH.md)).
- Kết hợp với `../profile_store.py` (đã có test phát hiện sửa lén `checksum` trong `../tests/test_du_lieu_va_profile.py`).
- Đặc tả con mức phát triển: [`dac_ta_luu_tru_va_don_dia_bang_chung.md`](dac_ta_luu_tru_va_don_dia_bang_chung.md) (`TC-EV-01..06`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`luu_tru_nguyen_tu/`](luu_tru_nguyen_tu/README.md) — Ghi ảnh nguyên tử kèm SHA-256 theo cấu trúc ngày, chống hỏng khi mất điện.
- [`chinh_sach_bao_luu/`](chinh_sach_bao_luu/README.md) — Phân hạng giữ ảnh (thường, sự cố, khóa pháp lý) và nâng hạng bảo lưu.
- [`don_dia_va_doi_soat/`](don_dia_va_doi_soat/README.md) — Tự dọn đĩa theo ngưỡng dung lượng và đối soát file mồ côi / mất file.
