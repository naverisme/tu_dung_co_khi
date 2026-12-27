# Đặc tả con: Đọc Thẻ RFID / QR & Nhập PIN (`xac_thuc_the/`)

> Đặc tả phát triển chi tiết cho các driver `rfid_hid.py`, `rfid_serial.py`, `sim_reader.py` triển khai giao thức `IdentityReader` tại [`__init__.py`](__init__.py).

---

## 1. Quy tắc Chuẩn hóa & Chống Tiêm Ký tự

```python
import re

VALID_UID_PATTERN = re.compile(r"^[0-9A-Z\-]{4,32}$")

def normalize_identifier(raw: str) -> str | None:
    cleaned = raw.replace("\r", "").replace("\n", "").strip().upper()
    if not VALID_UID_PATTERN.fullmatch(cleaned):
        return None
    return cleaned
```

- **Từ chối ngay** mọi chuỗi chứa ký tự điều khiển, khoảng trắng nội bộ, dấu nháy SQL (`'`, `;`, `--`) hoặc độ dài ngoài `[4..32]`.
- **Chống đọc lặp (`anti_bounce_s = 1.5`):** cùng một `identifier` gửi lại trong `1.5 s` bị bỏ qua (không tăng bộ đếm sai PIN và không mở lại phiên kế tiếp).

## 2. Xử lý An toàn PIN trong Bộ nhớ
1. UI gửi PIN theo từng phiên đăng nhập (độ dài `4–6` chữ số, chỉ nhận `0–9`).
2. `IdentityCredentials` **cấm** cài `__repr__` in lộ `pin` — luôn che thành `pin="***"`.
3. Xóa tham chiếu đối tượng chứa `pin` ngay sau khi `bao_mat/` băm `Argon2id` và trả kết quả.
4. **Cấm tuyệt đối** ghi `pin` vào file log, SQLite, thông báo lỗi hay gói hộp đen `.zip`.

## 3. Đặc tả `SimIdentityReader`
- Cho phép bơm chuỗi sự kiện theo hàng đợi phục vụ test tự động (`enqueue_card(uid)`, `enqueue_raw(bad_str)`, `simulate_disconnect()`).

## 4. Ma trận Kiểm thử Nghiệm thu (`TC-ID-*`)
| Mã TC | Kịch bản kiểm thử | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-ID-01` | Quẹt thẻ HID trả `"a1b2c3d4\r\n"` | Chuẩn hóa thành `"A1B2C3D4"` |
| `TC-ID-02` | Quẹt cùng thẻ `2` lần cách nhau `0.4s` | Chỉ phát `1` sự kiện, lần 2 bị lọc debounce |
| `TC-ID-03` | Bơm chuỗi `"'; DROP TABLE users;--"` | Trả `None`, không ném crash, ghi log `E301` |
| `TC-ID-04` | Kiểm tra log và `repr(creds)` khi có PIN `"123456"` | Không xuất hiện chuỗi `"123456"` ở bất kỳ đâu |
| `TC-ID-05` | Rút đầu đọc USB giữa giờ vận hành | `/health/ready` báo suy giảm, không crash app |
