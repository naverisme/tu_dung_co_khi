# Đặc tả Giao diện Kiosk Công nhân (`src/tang_4_giao_dien/kiosk_cong_nhan/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Màn hình cảm ứng tối giản tại tủ dành riêng cho `OPERATOR` mượn/trả dụng cụ trong `< 15 giây`.
- **Ranh giới:** **Chỉ chạy tại tủ (`Local-Only 127.0.0.1` / Native Qt6)**; không có menu cài đặt, không xem được giao dịch người khác, không tự bỏ qua lỗi.

## 2. Đặc tính & Hợp đồng Dữ liệu
- Nút bấm cảm ứng `≥ 56–64 px`, tương phản cao cho môi trường xưởng, tích hợp bàn phím số ảo.
- Ngôn ngữ tiếng Việt ngắn gọn, đồng bộ màu trạng thái với đèn tháp (Xanh / Vàng / Đỏ).
- Chỉ nhận trạng thái phiên từ FSM W1 (`IDLE`, `AUTHENTICATED`, `POSITIONING_TRAY`, `DOOR_OPEN`, `SELF_FIX_LOOP`, `COMMIT_PASS`, `LOCKED_DISCREPANCY`).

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
