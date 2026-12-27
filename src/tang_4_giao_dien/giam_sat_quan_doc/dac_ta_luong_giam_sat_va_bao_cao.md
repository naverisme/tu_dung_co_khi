# Đặc tả con: Luồng Xử lý Sai lệch, Nhập hàng `W4` & Báo cáo Quản đốc (`giam_sat_quan_doc/`)

> Thiết kế luồng tác nghiệp cho `SUPERVISOR` trên `SCR-SUP-01..04`, bổ sung cho [`README.md`](README.md), [`dac_ta_w2_setup_va_w3_ngoai_le.md`](../../tang_2_logic_va_thi_giac/quy_trinh/dac_ta_w2_setup_va_w3_ngoai_le.md) và [`dac_ta_w4_nhap_hang_va_kiem_ke.md`](../../tang_2_logic_va_thi_giac/quy_trinh/dac_ta_w4_nhap_hang_va_kiem_ke.md).

---

## 1. Phân tách Quyền Truy cập LAN vs Tại Tủ

| Tác vụ trên màn hình Quản đốc | Cho phép từ LAN (HTTPS)? | Bắt buộc tại tủ (`127.0.0.1`)? | Yêu cầu `Re-Auth (60s)` |
| :--- | :---: | :---: | :---: |
| Xem hàng đợi `discrepancies`, ảnh đã kiểm SHA-256 | **Có** | — | Không |
| Xem tồn kho, danh sách dụng cụ quá hạn mượn | **Có** | — | Không |
| Giải tỏa phiếu sai lệch (`W3`) / khóa tạm `OPERATOR` | **Có** | — | **Có** |
| Xuất báo cáo CSV/PDF kiểm toán | **Có** | — | Khuyến nghị (bắt buộc ghi `audit_logs`) |
| Mở tủ nhập hàng / xuất hủy / kiểm kê (`W4`) | **KHÔNG (`E303`)** | **BẮT BUỘC** | **Có** |

---

## 2. Lưu đồ 3 Tác nghiệp Trọng tâm của Quản đốc

```mermaid
flowchart TD
    DASH["SCR-SUP-01: Hang doi sai lech & canh bao qua han"] --> CASE1["A. Giai toa W3"]
    DASH --> CASE2["B. Nhap hang / Kiem ke W4 (chi tai tu)"]
    DASH --> CASE3["C. Xuat bao cao kiem toan (CSV/PDF)"]

    CASE1 --> IMG["Mo anh BEFORE / AFTER / OVERLAY (kiem SHA-256)"]
    IMG --> ACT["Chon ACCEPT / KEEP / MARK_LOST + note >= 5 ky tu + Re-Auth"]
    ACT --> CHK{"actor != culprit?"}
    CHK -->|"Khong"| E304["Chan E304 (403)"]
    CHK -->|"Co"| OK1["Cap nhat ledger + mo khoa khay + audit_logs"]

    CASE2 --> W4["Chon RESTOCK / SCRAP_REMOVE / CYCLE_COUNT + document_ref + Re-Auth"]
    W4 --> OK2["Chay FSM W4 (lock_id=1) -> Commit nguyen tu"]

    CASE3 --> FLT["Chon khoang ngay / khay / nhan vien (chi doc)"]
    FLT --> OK3["Xuat file + ghi audit_logs(action='EXPORT_REPORT')"]
```

---

## 3. Quy tắc An toàn & Truy xuất Dữ liệu

1. **Xác thực ảnh trước khi hiển thị (`SCR-SUP-01`):** nếu `read_verified_evidence()` trả `E502`, hiển thị khung cảnh báo đỏ thay vì render ảnh có dấu hiệu bị sửa hoặc hỏng.
2. **Bảo vệ dữ liệu lớn khi xuất báo cáo (`SCR-SUP-04`):** giới hạn khoảng thời gian mặc định `<= 31 ngày / lượt xuất` và xuất theo dạng streaming để không kéo RAM Pi 4 vượt ngưỡng `> 512 MB`.
3. **Cảnh báo quá hạn (`SCR-SUP-03`):** tự động đánh dấu màu cam mọi dụng cụ có `holder_user_id != NULL` quá ngưỡng `overdue_hours` cấu hình theo nhóm đồ (không tự động trừ lương hay khóa tài khoản nếu Quản đốc chưa xác nhận).

---

## 4. Ma trận Kiểm thử Nghiệm thu (`TC-UI-SUP-*`)

| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-UI-SUP-01` | Quản đốc mở giải tỏa nhưng chưa nhập lại mật khẩu/PIN | Bật hộp `Re-Auth`; gửi thẳng API thiếu token bị chặn `E302` |
| `TC-UI-SUP-02` | Quản đốc tự bấm giải tỏa phiếu có `culprit_user_id == actor` | Chặn cứng `E304` (`403`), ghi vết vào `audit_logs` |
| `TC-UI-SUP-03` | Bấm kích hoạt `RESTOCK` từ trình duyệt máy tính LAN | Bị chặn `E303`, hiện thông báo *"Vui lòng thực hiện trực tiếp tại màn hình tủ"* |
| `TC-UI-SUP-04` | Xuất báo cáo CSV giao dịch 7 ngày | File đúng mã hóa UTF-8 (có BOM nếu cần mở Excel), ghi `EXPORT_REPORT` vào `audit_logs` |
| `TC-UI-SUP-05` | Mở ảnh bằng chứng đã bị chỉnh sửa 1 byte trên đĩa | Không render ảnh, hiện cảnh báo `E502` |
| `TC-UI-SUP-06` | Giải tỏa hợp lệ với ghi chú rỗng hoặc chỉ khoảng trắng | Form và backend đều từ chối (`400`) |
