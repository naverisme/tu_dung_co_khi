# Tầng 4 — Giao diện Tương tác (`tang_4_giao_dien/`)

Giao diện được tách hẳn thành **4 thư mục con theo từng mục đích / vai trò**, dùng chung 1 điểm khởi chạy `app.py` (không sửa Tầng 1–3 khi mở rộng giao diện):

```mermaid
flowchart TB
    APP["app.py (Cong khoi chay / FastAPI hoac Native Qt6)"]
    APP --> K["kiosk_cong_nhan/ (Cong nhan muon/tra tai tu)"]
    APP --> S["giam_sat_quan_doc/ (Quan doc xem & giai toa sai lech)"]
    APP --> E["ky_su_setup_va_bao_tri/ (Ky su Setup, I/O Diag & 24/7)"]
    APP --> B["bang_kiem_chung_va_mo_phong/ (Dang chay: API, Web Offline, SIM Pi 4)"]
```

| Thư mục giao diện | Vai trò / Mục đích | Trạng thái |
| :--- | :--- | :--- |
| [`kiosk_cong_nhan/`](kiosk_cong_nhan/README.md) | Giao diện cảm ứng mượn/trả tại tủ (`Local-Only`) | Khung thiết kế |
| [`giam_sat_quan_doc/`](giam_sat_quan_doc/README.md) | Hàng đợi sai lệch, đối chiếu ảnh, giải tỏa, báo cáo | Khung thiết kế |
| [`ky_su_setup_va_bao_tri/`](ky_su_setup_va_bao_tri/README.md) | Setup Wizard, Live I/O PLC, quản lý user & backup | Khung thiết kế |
| [`bang_kiem_chung_va_mo_phong/`](bang_kiem_chung_va_mo_phong/README.md) | API, giao diện offline, 11 kịch bản giả lập & script đóng gói Pi 4 | **Đang chạy** |

Tài liệu: [HMI Công nghiệp & Vận hành 24/7 trên Pi 4](../../docs/04_tang_4_giao_dien/giao_dien_hmi_va_247.md).
