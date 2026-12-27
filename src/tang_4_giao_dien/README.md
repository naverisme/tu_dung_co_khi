# Đặc tả Tầng 4 — Giao diện Tương tác (`src/tang_4_giao_dien/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Cung cấp các màn hình tương tác tách biệt theo từng vai trò người dùng và bộ kiểm chứng/giả lập trên Raspberry Pi 4.
- **Ranh giới:** Chỉ gọi xuống Tầng 2/Tầng 3 qua mặt tiền dịch vụ công khai; tuyệt đối **không** chứa thuật toán thị giác hay truy cập trực tiếp driver PLC ở tầng giao diện.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **Phục vụ 100% offline** (không CDN, không phụ thuộc Internet).
- **2 phương án triển khai:** Native HMI (`PySide6/Qt6` nhẹ ~180–230 MB RAM trên Pi 4) hoặc Web App offline qua `app.py` (FastAPI).
- Mọi thao tác nhạy cảm từ UI chỉ là gửi yêu cầu — kiểm tra quyền thật sự nằm ở Tầng 3 (`bao_mat/`).

## 3. Logic Cốt lõi
1. **Phân tách tuyệt đối 4 mục đích giao diện** vào 4 thư mục con riêng.
2. **Hiển thị trực quan tức thì:** tô xanh hốc đạt, vòng đỏ đúng hốc lỗi/tràn viền/FOD, hiện đồng hồ đếm ngược thời gian mở cửa.
3. **Đồng bộ với đèn tháp/còi** tại tủ và không giữ phiên quá hạn (`idle timeout`).

## 4. Quy trình Hoạt động
```mermaid
flowchart TB
    APP["app.py (Cong khoi chay / FastAPI hoac Native Qt6)"]
    APP --> K["kiosk_cong_nhan/ (Cong nhan muon/tra tai tu)"]
    APP --> S["giam_sat_quan_doc/ (Quan doc xem & giai toa sai lech)"]
    APP --> E["ky_su_setup_va_bao_tri/ (Ky su Setup, I/O Diag & 24/7)"]
    APP --> B["bang_kiem_chung_va_mo_phong/ (Dang chay: API, Web Offline, SIM Pi 4)"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động hiển thị |
| :---: | :--- | :--- |
| `E303` | Mở `/kiosk` từ máy LAN để kích mở cửa | Chặn ở Backend, hiện thông báo chỉ thao tác tại tủ |
| `E301` | Hết hạn phiên (`30–45s` / `10–15m`) | Tự xóa phiên, quay về màn hình đăng nhập |
| `E205` | Mất kết nối PLC | Hiện banner đỏ khóa thao tác toàn màn hình |

## 6. Cấu trúc File & Kiểm chứng
- `app.py` · [`kiosk_cong_nhan/`](kiosk_cong_nhan/README.md) · [`giam_sat_quan_doc/`](giam_sat_quan_doc/README.md) · [`ky_su_setup_va_bao_tri/`](ky_su_setup_va_bao_tri/README.md) · [`bang_kiem_chung_va_mo_phong/`](bang_kiem_chung_va_mo_phong/README.md)
- Tài liệu chi tiết: [giao_dien_hmi_va_247.md](../../docs/04_tang_4_giao_dien/giao_dien_hmi_va_247.md).
- Đặc tả con mức phát triển: [`dac_ta_hmi_va_van_hanh_247_pi4.md`](dac_ta_hmi_va_van_hanh_247_pi4.md) (`TC-OPS-01..08`).
