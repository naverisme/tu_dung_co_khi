# Đặc tả con: Luồng Tương tác & Xử lý Lỗi trên Kiosk Công nhân (`kiosk_cong_nhan/`)

> Thiết kế luồng màn hình từng bước cho `SCR-OP-01..04` chạy `Local-Only` tại tủ, bổ sung cho [`README.md`](README.md), [`dac_ta_hmi_va_van_hanh_247_pi4.md`](../dac_ta_hmi_va_van_hanh_247_pi4.md) và [`dac_ta_w1_session_fsm.md`](../../tang_2_logic_va_thi_giac/quy_trinh/dac_ta_w1_session_fsm.md).

---

## 1. Quy chuẩn Hiển thị Công nghiệp tại Tủ

- **Độ phân giải mục tiêu:** `1024×600` hoặc `1280×720` cảm ứng găng tay → kích thước nút bấm tối thiểu **`56×56 px`**, khoảng cách giữa 2 nút `>= 12 px`.
- **Không phụ thuộc Internet:** `0` CDN, `0` font tải từ mạng ngoài; toàn bộ asset nhúng cục bộ.
- **Định danh rõ người dùng & trạng thái tủ:** thanh tiêu đề luôn hiển thị tên ngắn (sau đăng nhập), trạng thái `PLC READY / OFFLINE`, đồng hồ thực tế và nút **`HỦY / ĐĂNG XUẤT`**.

---

## 2. Lưu đồ Điều hướng 4 Màn hình (`SCR-OP-01..04`)

```mermaid
flowchart LR
    S1["SCR-OP-01: Quet RFID + PIN (sai 5 lan -> khoa 5p)"] -->|"AUTH_OK"| S2["SCR-OP-02: Chon MUON / TRA + Khay"]
    S2 -->|"Timeout 45s / Huy"| S1
    S2 -->|"MOVE_TRAY -> BEFORE_OK"| S3["SCR-OP-03: Cua MO (dem nguoc 120s + nhac Z-Beam)"]
    S3 -->|"Dong cua + Z-Beam = 1"| WAIT["Dang chup AFTER & kiem dinh (< 1.5s)"]
    WAIT -->|"PASS"| S4P["SCR-OP-04A: XANH - Tu dang xuat sau 3s"]
    WAIT -->|"HAZARD/FOD (luot <= 2)"| S4F["SCR-OP-04B: VONG DO hoc loi + Nut Mo lai sua"]
    WAIT -->|"SPOOF/SWAP/REVIEW/Het luot"| S4L["SCR-OP-04C: DO - Khoa khay, cho Quan doc"]
    S4F -->|"Bam Mo lai sua"| S3
    S4P --> S1
    S4L -->|"Bam Da hieu (sau 5s)"| S1
```

---

## 3. Hành vi Màn hình Toàn cục (Biểu ngữ Khẩn cấp)

| Sự kiện nền | Màn hình phản ứng | Quyền bấm của Công nhân |
| :--- | :--- | :--- |
| `E201` (`E_STOP_ACTIVE`) | Phủ toàn màn hình nền đỏ: *"ĐANG DỪNG KHẨN CẤP — KHÔNG MỞ TỦ"* | Không có nút bỏ qua; chờ nhả E-Stop vật lý |
| `E202` (`LIGHT_CURTAIN_BLOCKED`) | Phủ cảnh báo cam: *"CÓ VẬT CẢN CỬA/MÀN QUANG"* | Không có nút bỏ qua |
| `E205` (`PLC_LINK_DOWN`) / `E501` (`DISK_FULL`) | Banner đỏ khóa đăng nhập mới trên `SCR-OP-01` | Báo kỹ thuật kiểm tra tủ |
| `E401` (`CABINET_BUSY`) | Hiện thông báo ngắn `3s`: *"Tủ đang có phiên thao tác"* | Tự về `SCR-OP-01` |

- **Chống chạm đúp (Debounce):** mọi nút gửi lệnh (`SELECT_TRAY`, `OPEN_TO_FIX`, `SUBMIT_PIN`) khóa trạng thái `disabled` ngay sau lần chạm đầu tiên cho tới khi backend phản hồi.

---

## 4. Ma trận Kiểm thử Nghiệm thu (`TC-UI-OP-*`)

| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-UI-OP-01` | Đếm số chạm cho 1 lượt mượn đồ chuẩn | Hoàn tất trong `<= 5` lần chạm từ `SCR-OP-01` đến khi mở cửa |
| `TC-UI-OP-02` | Không chạm màn hình tại `SCR-OP-02` trong `45s` | Tự hủy phiên, xóa PIN/token trên RAM, về `SCR-OP-01` |
| `TC-UI-OP-03` | Mở cửa quá `120s` chưa đóng | Đồng hồ chuyển đỏ nhấp nháy kèm thông báo nhắc đóng cửa & kiểm tra tia Z |
| `TC-UI-OP-04` | Lỗi `MECHANICAL_HAZARD` lượt `1` | Hiển thị ảnh `OVERLAY` tô vòng đỏ đúng hốc lỗi và nút `Mở lại sửa (1/2)` |
| `TC-UI-OP-05` | Lỗi `MATERIAL_SPOOF_SUSPECTED` | **Ẩn** nút mở lại sửa; hiện màn `LOCKED_DISCREPANCY` |
| `TC-UI-OP-06` | Gọi endpoint thao tác của `SCR-OP-02/03` từ IP LAN khác `127.0.0.1` | Server trả `E303` (`403`), Kiosk vẫn an toàn |
