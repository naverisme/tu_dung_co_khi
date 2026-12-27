# Đặc tả con: `W2 Setup & Hiệu chỉnh` + `W3 Ngoại lệ & Giải tỏa` (`quy_trinh/`)

> Thiết kế mức cài đặt cho 2 quy trình quản trị và kiểm toán bổ sung cho [`quy_trinh/README.md`](README.md).

---

## 1. `W2 — Commissioning & Versioning Workflow` (7 Bước Có Cổng Kiểm duyệt)

```mermaid
flowchart LR
    B1["1. MAINTENANCE"] --> B2["2. CALIB (K,D) + 4 Tag"]
    B2 --> B3["3. Polygon Hoc"]
    B3 --> B4["4. Hoc Nen (N>=5 anh)"]
    B4 --> B5["5. Mau Vat lieu T2"]
    B5 --> B6{"6. DRY-RUN (4 cong)"}
    B6 -->|"PASS"| B7["7. Re-Auth + PUBLISH vN"]
    B6 -->|"FAIL"| B3
    B7 -.->|"Loi thuc dia (<2s)"| RB["ROLLBACK ve v(N-1)"]
```

- **4 cổng `DRY-RUN` bắt buộc để chuyển `DRAFT → VERIFIED`:**
  1. `reprojection_error_px <= 2.0` (khuyến nghị thực địa `<= 1.0 px`).
  2. Tập ảnh khay rỗng: `100%` hốc là `VACANT`, `fod_count == 0`.
  3. Tập ảnh khay đủ đồ: `100%` hốc là `OCCUPIED`, `0` báo tràn viền giả.
  4. Tập ảnh thử sự cố (đặt kênh viền / vật lạ / vật giả): bắt đúng `100%` lỗi.
- **Hoán đổi nguyên tử (`PUBLISH vN`):**
  - Ghi toàn bộ `arrays.npz` + `profile.json` + `manifest.sha256` vào thư mục tạm `profiles/<tray_id>/vN.tmp/`.
  - `fsync` → `os.replace()` thành `vN/`.
  - Trong 1 transaction SQLite: cập nhật bản cũ thành `ARCHIVED`, bản mới thành `ACTIVE`, cập nhật `trays.active_profile_version = N`, ghi `audit_logs(action="PROFILE_PUBLISHED")`.
- **Hoàn nguyên (`ROLLBACK`):** trỏ lại `trays.active_profile_version = N-1` sau khi kiểm tra lại `manifest.sha256` của bản `v(N-1)` — thời gian chuyển `< 2 s`.

## 2. `W3 — Discrepancy & Supervisor Resolution Workflow`

| `action` (khớp `ledger.py`) | Tác động lên Sổ cái `pockets` | Tác động lên `trays.status` |
| :--- | :--- | :--- |
| `ACCEPT_OBSERVED_STATE` | Ghi đè theo trạng thái ảnh quan sát (`override_pocket_states`) | Mở khóa về `ACTIVE` nếu hết phiếu `OPEN` |
| `KEEP_LEDGER_STATE` | Giữ nguyên sổ cái cũ (dùng khi báo động giả) | Mở khóa về `ACTIVE` nếu hết phiếu `OPEN` |
| `MARK_LOST` | Ghi nhận mất mát, bắt buộc `holder_operator_id` hoặc gắn sự cố kiểm kê | Mở khóa về `ACTIVE` sau khi ghi biên bản |

- **Luật bất biến W3:**
  1. `Re-Auth token` hợp lệ (dùng 1 lần, hạn `60s`).
  2. `actor_user_id != culprit_user_id` (`No Self-Approval` — vi phạm trả `E304`).
  3. Nếu `culprit` là chính `SUPERVISOR` duy nhất → phải chuyển `ADMIN` hoặc `SUPERVISOR` khác giải tỏa kèm cờ `escalated_override = 1`.
  4. `note.strip()` không rỗng (tối thiểu `5` ký tự giải thích).
  5. Cập nhật `audit_logs` lưu đủ `before_json` và `after_json`.

## 3. Ma trận Kiểm thử Nghiệm thu (`TC-W2-*`, `TC-W3-*`)
| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-W2-01` | Bật `MAINTENANCE` khi khay đang có `active_sessions` | Từ chối `E401` |
| `TC-W2-02` | Bấm `PUBLISH` khi chưa chạy `DRY-RUN` (trạng thái `DRAFT`) | Từ chối, chỉ nhận bản `VERIFIED` |
| `TC-W2-03` | `DRY-RUN` báo `1` hốc giả `OCCUPIED` trên ảnh rỗng | Ở lại `DRAFT`, trả danh sách hốc trượt |
| `TC-W2-04` | `PUBLISH v2` thành công rồi `ROLLBACK` | `v1` active lại `< 2s`, `v2` giữ lịch sử `ARCHIVED` |
| `TC-W2-05` | Sửa `1` byte `arrays.npz` của bản `v1` trước khi `ROLLBACK` | Từ chối `E502`, không nạp profile lỗi |
| `TC-W2-06` | `PUBLISH` thiếu `Re-Auth` | Chặn `E302` |
| `TC-W3-01` | Supervisor tự giải tỏa phiếu do chính mình gây ra | Chặn `E304 (403)` |
| `TC-W3-02` | Giải tỏa với ghi chú rỗng `"   "` | Chặn `ValueError` / `400` |
| `TC-W3-03` | Giải tỏa phiếu thứ `1` khi khay còn `1` phiếu `OPEN` khác | `open_discrepancy_count == 1`, khay **chưa** mở khóa |
| `TC-W3-04` | Giải tỏa phiếu cuối cùng trên khay | `open_discrepancy_count == 0`, khay về `ACTIVE` |
| `TC-W3-05` | Giải tỏa lại cùng `discrepancy_id` lần `2` | Từ chối `already resolved` |
| `TC-W3-06` | Kiểm tra `audit_logs` sau khi `MARK_LOST` | Đủ `actor`, `before_json`, `after_json`, chuỗi băm hợp lệ |
