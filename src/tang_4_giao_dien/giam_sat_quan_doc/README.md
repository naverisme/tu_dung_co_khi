# Đặc tả Giao diện Giám sát Quản đốc (`src/tang_4_giao_dien/giam_sat_quan_doc/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Màn hình nghiệp vụ cho `SUPERVISOR` theo dõi tồn kho, xử lý sai lệch, giải tỏa khóa khay và xuất báo cáo kiểm toán.
- **Ranh giới:** Mở được trên LAN nội bộ (HTTPS), nhưng **mở tủ khẩn cấp bắt buộc có mặt tại tủ (`127.0.0.1`)**. Không được sửa tham số Vision hoặc xóa lịch sử.

## 2. Đặc tính & Danh mục Màn hình (`SCR-SUP-01..04`)
| Mã màn hình | Tên | Lệnh gửi / Dữ liệu đọc | Ràng buộc Bảo mật |
| :---: | :--- | :--- | :--- |
| `SCR-SUP-01` | Hàng đợi sai lệch | Đọc `discrepancies`, ảnh `BEFORE/AFTER/OVERLAY` | Xác thực lại `SHA-256` ảnh trước khi hiển thị |
| `SCR-SUP-02` | Chi tiết & Giải tỏa | Gửi `ACCEPT_OBSERVED_STATE`/`KEEP_LEDGER_STATE`/`MARK_LOST` | Bắt buộc `Re-Auth (60s)`, `note` không rỗng, cấm tự duyệt (`E304`) |
| `SCR-SUP-03` | Tồn kho & Quá hạn | Đọc `pockets`, `holder_user_id`, thời gian giữ | Cho phép khóa tạm tài khoản `OPERATOR` |
| `SCR-SUP-04` | Lịch sử & Báo cáo | Xuất CSV/PDF từ `transactions` (chỉ đọc) | Ghi vết người xuất vào `audit_logs` |

**Tiêu chí nghiệm thu (DoD):** không giải tỏa được khi thiếu `Re-Auth` hoặc khi `actor == culprit`; mọi biên bản giải tỏa lưu vĩnh viễn và hạ `open_discrepancy_count`.

## 3. Logic Cốt lõi
1. **Xác thực lại (Re-Auth):** mọi lệnh giải tỏa/mở khẩn/khóa tạm công nhân đều yêu cầu nhập lại PIN/mật khẩu (`token` hết hạn sau `60s`).
2. **Chống tự duyệt lỗi (`No Self-Approval`):** backend chặn `403` nếu chính Quản đốc gây ra phiếu sai lệch.
3. **Ghi vết truy xuất dữ liệu:** mọi lần xuất báo cáo CSV đều ghi vào `audit_logs`.

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    INB["1. Mo phieu sai lech (OPEN)"] --> VIEW["2. Xem anh Before/After/Overlay + Nhan vien"]
    VIEW --> REAUTH["3. Xac thuc lai (Re-Auth)"]
    REAUTH --> CHK{"Co tu duyet loi minh?"}
    CHK -->|"Co"| E304["Chan E304 (403)"]
    CHK -->|"Khong"| RES["4. Ghi bien ban + Mo khoa khay + Audit Log"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E302` | Chưa Re-Auth khi bấm giải tỏa | Bật hộp thoại nhập lại PIN/mật khẩu |
| `E304` | Cố tình tự duyệt lỗi chính mình | Từ chối `403`, yêu cầu Quản đốc khác |
| `E502` | Ảnh bằng chứng sai checksum SHA-256 | Không hiển thị ảnh giả, cảnh báo đỏ |

## 6. Cấu trúc File & Kiểm chứng
- `__init__.py` — khung thiết kế chờ triển khai ở Giai đoạn 4 ([LO_TRINH.md](../../../docs/LO_TRINH.md)).
- Đặc tả con mức phát triển: [`dac_ta_luong_giam_sat_va_bao_cao.md`](dac_ta_luong_giam_sat_va_bao_cao.md) (`TC-UI-SUP-01..06`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`hang_doi_sai_lech/`](hang_doi_sai_lech/README.md) — Xem danh sách sai lệch, đối chiếu ảnh bằng chứng và thao tác giải tỏa.
- [`nhap_hang_va_kiem_ke/`](nhap_hang_va_kiem_ke/README.md) — Giao diện cho Quản đốc thực hiện nhập hàng, xuất hủy và kiểm kê tại tủ.
- [`ton_kho_va_bao_cao/`](ton_kho_va_bao_cao/README.md) — Theo dõi tồn kho, cảnh báo quá hạn, khóa tạm công nhân và xuất báo cáo.
