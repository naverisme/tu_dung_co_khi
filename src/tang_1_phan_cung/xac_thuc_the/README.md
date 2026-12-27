# Đặc tả Đầu đọc Thẻ Định danh (`src/tang_1_phan_cung/xac_thuc_the/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Thu nhận thông tin định danh người dùng chính tại tủ thông qua **thẻ RFID (HID/Serial/Wiegand), mã QR và bàn phím số PIN**.
- **Ranh giới:** Chỉ đọc và chuẩn hóa thông tin đầu vào (`IdentityCredentials`). **Không** tự đối chiếu mật khẩu hay quyết định quyền hạn — việc kiểm chứng thuộc Tầng 3 (`bao_mat/`).

## 2. Đặc tính & Hợp đồng Dữ liệu
- **`IdentityCredentials(frozen=True)`:** `method` (`"RFID"`, `"QR"`, `"PIN"`), `identifier` (UID thẻ đã chuẩn hóa), `pin` (chỉ giữ trong RAM khi xác thực, cấm ghi log).
- **`IdentityReader(Protocol)`:** hàm `read_credentials(timeout_s: float = 10.0) -> IdentityCredentials | None`.

## 3. Logic Cốt lõi
1. **Ưu tiên kênh xác định:** RFID/QR + PIN phản hồi `< 5 ms`, không bị ảnh hưởng bởi khẩu trang, kính bảo hộ, dầu mỡ hay ngược sáng trong xưởng cơ khí.
2. **Chống đọc lặp & làm sạch chuỗi HID:** bỏ qua cùng một UID quẹt liên tiếp trong `1.5s`; cắt ký tự `\r\n`, chuẩn hóa chữ hoa (`UPPER_HEX`) và từ chối chuỗi ngoài `[4..32]` ký tự.
3. **Bảo vệ dữ liệu nhạy cảm:** xóa chuỗi PIN ngay sau khi gửi sang `bao_mat/`, tuyệt đối không lưu plaintext hay in ra log.
4. **Tiêu chí nghiệm thu (DoD):** đọc giả lập `100/100` thẻ đúng UID, chống lặp quẹt nhanh trong `1.5s`, và không xuất hiện chuỗi PIN trong log kiểm thử.

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    CARD["Cong nhan quet the RFID / QR"] --> READ["xac_thuc_the (Debounce + Chuan hoa UID)"]
    READ --> PIN["Nhap PIN 4-6 so tai man hinh tu"]
    PIN --> SEC["Gui IdentityCredentials sang Tang 3 (bao_mat/)"]
    SEC -->|"Hop le"| OK["Chuyen FSM sang AUTHENTICATED (45s)"]
    SEC -->|"Sai"| DENY["Bao E301 (sai 5 lan khoa 5 phut)"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E301` | Quẹt thẻ lỗi định dạng / không tồn tại | Từ chối phiên, ghi bộ đếm thất bại |
| `E203` | Mất kết nối đầu đọc USB/Serial | Chặn đăng nhập thẻ, báo tình trạng ở `/health/ready` |
| `E303` | Gửi lệnh đăng nhập Kiosk từ mạng LAN | Gatekeeper chặn ngay (`Local-Only`) |

## 6. Cấu trúc File & Kiểm chứng
- `__init__.py` — đã khai báo hợp đồng `IdentityCredentials` và `IdentityReader`.
- Kế hoạch mở rộng (Giai đoạn 1 trong [LO_TRINH.md](../../../docs/LO_TRINH.md)): thêm driver `rfid_hid.py`, `rfid_serial.py`, `sim_reader.py` và thư mục `tests/`.
- Đặc tả con mức phát triển: [`dac_ta_doc_the_rfid_qr_pin.md`](dac_ta_doc_the_rfid_qr_pin.md) (`TC-ID-01..05`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`doc_the_rfid/`](doc_the_rfid/README.md) — Đọc UID từ đầu đọc HID/Serial/Wiegand, chuẩn hóa và chống quẹt lặp.
- [`doc_ma_qr/`](doc_ma_qr/README.md) — Quét mã QR định danh nhân viên hoặc mã phiếu vật tư.
- [`nhap_ma_pin/`](nhap_ma_pin/README.md) — Thu nhận mã PIN trên RAM và xóa ngay sau khi xác thực.
