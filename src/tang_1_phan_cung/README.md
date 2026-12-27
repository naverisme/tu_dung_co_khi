# Đặc tả Tầng 1 — Điều khiển Phần cứng & Thiết bị (`src/tang_1_phan_cung/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Cô lập toàn bộ trình điều khiển thiết bị vật lý bên trong tủ cơ khí (PLC, Camera/LED, đầu đọc thẻ, cảm biến) dưới các giao diện trừu tượng chạy được cả ở chế độ thật (`REAL_HW`) và giả lập (`SIM`).
- **Ranh giới:** **Cấm** import Tầng 2 (`tang_2_logic_va_thi_giac`), Tầng 3 (`tang_3_du_lieu_bao_mat`), Tầng 4 (`tang_4_giao_dien`) hoặc `fastapi`.

## 2. Đặc tính & Hợp đồng Dữ liệu
- Mọi thiết bị phải có chế độ **Fail-Closed**: mất kết nối hoặc chưa khóa cấu hình thì trả lỗi rõ ràng, không đoán giá trị mặc định an toàn.
- Dữ liệu trả lên Tầng 2 là cấu trúc bất biến (khung ảnh BGR + SHA-256, trạng thái `PlcPublishReport`, đối tượng `IdentityCredentials`).

## 3. Logic Cốt lõi
1. **PLC (`plc/`):** Single-Writer, Watchdog 2 chiều, Nonce đơn điệu, Write-then-Readback trước cờ hoàn tất.
2. **Camera (`camera/`):** Khóa cứng AE/AWB/AF/Gain, đồng bộ đèn LED, xả ring-buffer cũ, median burst.
3. **Thẻ định danh (`xac_thuc_the/`):** Đầu đọc RFID/QR + PIN làm chuẩn chính phản hồi `< 5 ms`.
4. **Cảm biến & I/O (`cam_bien/`):** LoadCell cân linh kiện rời, đèn tháp, còi, nhiệt độ CPU Pi 4, tín hiệu mất điện UPS.

## 4. Quy trình Hoạt động
```mermaid
flowchart TB
    CMD["Lenh tu Tang 2 (Doc cam bien / Chup anh / Xuat quyen PLC)"] --> PLC["plc/ (Modbus Single-Writer)"]
    CMD --> CAM["camera/ (Khoa AE/AWB/AF + LED)"]
    CMD --> ID["xac_thuc_the/ (RFID / QR / PIN)"]
    CMD --> SEN["cam_bien/ (LoadCell / Den / Coi / UPS)"]
    PLC --> OUT["Su kien / Du lieu da kiem toan toan ven (hoac ma loi E2xx)"]
    CAM --> OUT
    ID --> OUT
    SEN --> OUT
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E201` | Nhấn `E-Stop` | PLC cắt động cơ cứng `< 20 ms` |
| `E202` | Chắn rèm quang cửa | PLC dừng hành trình cửa/trục xoay |
| `E205` | Mất kết nối PLC / Watchdog hết hạn | Fail-closed, khóa phiên mới, tự nối lại giãn dần |
| `E206` | Chắn tia quang trục Z | Chặn xoay tuyệt đối |
| `E207` | Đọc ngược thanh ghi PLC lệch | Không bật cờ `VISION_INSPECTION_DONE` |

## 6. Cấu trúc File & Kiểm chứng
- [`plc/`](plc/README.md) · [`camera/`](camera/README.md) · [`xac_thuc_the/`](xac_thuc_the/README.md) · [`cam_bien/`](cam_bien/README.md)
- Chạy toàn bộ test Tầng 1: `python -m pytest src/tang_1_phan_cung/ -q`.
