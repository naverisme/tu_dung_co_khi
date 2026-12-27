# Đặc tả Giao diện Kiosk Công nhân (`src/tang_4_giao_dien/kiosk_cong_nhan/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Màn hình cảm ứng tối giản tại tủ dành riêng cho `OPERATOR` mượn/trả dụng cụ trong `< 15 giây`.
- **Ranh giới:** **Chỉ chạy tại tủ (`Local-Only 127.0.0.1` / Native Qt6)**; không có menu cài đặt, không xem được giao dịch người khác, không tự bỏ qua lỗi.

## 2. Đặc tính & Danh mục Màn hình (`SCR-OP-01..04`)
| Mã màn hình | Tên | Lệnh gửi / Sự kiện nhận | Ràng buộc UX & An toàn |
| :---: | :--- | :--- | :--- |
| `SCR-OP-01` | Chờ quẹt thẻ | Nhận `RFID_SCANNED`, gửi `LOGIN_RFID_PIN` | Bàn phím số `≥ 56 px`, ẩn nút cài đặt |
| `SCR-OP-02` | Chọn đồ mượn/trả | Gửi `SELECT_TRAY_INTENT` (`BORROW`/`RETURN`) | Chỉ hiện nhóm đồ user được phép, idle `45s` |
| `SCR-OP-03` | Mở / đóng cửa | Nhận `DOOR_OPEN`, `DOOR_CLOSED_SAFE` | Đồng hồ đếm ngược `120s`, nhắc rõ chắn tia Z |
| `SCR-OP-04` | Kết quả kiểm định | Nhận `COMMIT_PASS`, `SELF_FIX_LOOP`, `LOCKED` | Xanh tự thoát `3s`; vòng đỏ hốc lỗi `≤ 2` lượt |

**Tiêu chí nghiệm thu (DoD):** hoàn tất 1 lượt mượn/trả `≤ 5` lần chạm, `0` tài nguyên CDN ngoài, gọi lệnh mở cửa từ IP khác `127.0.0.1` bị chặn `E303`.

## 3. Logic Cốt lõi
1. **4 màn hình tuyến tính:** `Quẹt thẻ RFID + PIN` → `Chọn đồ mượn/trả` → `Mở/đóng cửa + đếm ngược 120s` → `Kết quả PASS / Vòng đỏ hốc lỗi`.
2. **Tự đăng xuất an toàn:** thoát về `IDLE` sau `3s` khi `PASS` hoặc sau `30–45s` không chạm.
3. **Hướng dẫn tự sửa đúng hốc:** chỉ hiện nút mở lại cửa khi lỗi thuộc `HAZARD`/`FOD` và còn lượt (`≤ 2`).

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    S1["1. Quet the + PIN"] --> S2["2. Chon do muon/tra"]
    S2 --> S3["3. Mo/dong cua (dem 120s)"]
    S3 --> S4{"Ket qua?"}
    S4 -->|"PASS"| OUT["Hien xanh 3s -> Tu dang xuat"]
    S4 -->|"HAZARD/FOD <= 2"| FIX["Vong do hoc loi -> Mo sua"]
    S4 -->|"SPOOF/SWAP/Het luot"| LOCK["Bao khoa cho Quan doc"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E301` | Sai PIN nhiều lần | Khóa tạm 5 phút, báo rõ thời gian chờ |
| `E401` | Tủ đang có phiên khác | Hiện thông báo chờ hoàn tất phiên trước |
| `E402` | Cửa mở quá `120s` | Nhấp nháy vàng + còi nhắc đóng cửa |

## 6. Cấu trúc File & Kiểm chứng
- `__init__.py` — khung thiết kế chờ triển khai ở Giai đoạn 4 ([LO_TRINH.md](../../../docs/LO_TRINH.md)).
- Đặc tả con mức phát triển: [`dac_ta_luong_man_hinh_kiosk.md`](dac_ta_luong_man_hinh_kiosk.md) (`TC-UI-OP-01..06`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`man_hinh_dang_nhap/`](man_hinh_dang_nhap/README.md) — Màn hình chờ quẹt thẻ và nhập mã PIN cảm ứng tại tủ.
- [`man_hinh_chon_do/`](man_hinh_chon_do/README.md) — Giao diện chọn mượn/trả dụng cụ theo nhóm quyền được cấp.
- [`man_hinh_cua_va_ket_qua/`](man_hinh_cua_va_ket_qua/README.md) — Đếm ngược đóng cửa, hiển thị PASS, hướng dẫn tự sửa vòng đỏ hoặc báo khóa.
