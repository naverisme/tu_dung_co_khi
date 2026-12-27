# Tầng 4 — Giao diện Tương tác & Mô phỏng (`layer4_interface/`)

Tầng rìa ngoài cùng kết nối người dùng / công cụ kiểm thử với 3 tầng lõi bên trong. Sau này có thể gắn thêm Native HMI (`PySide6/Qt6`) ngay tại thư mục này mà không sửa 1 dòng code nào ở Tầng 1–3.

## Cấu trúc thư mục
- [`app.py`](app.py) — Ứng dụng FastAPI độc lập chạy nhẹ trên Raspberry Pi 4.
- [`api.py`](api.py) — Các endpoint kiểm soát số lượng (`/api/v2/quantity/*`).
- [`sim_api.py`](sim_api.py) — Các endpoint điều khiển giả lập (`/api/v2/sim/*`).
- [`simulator.py`](simulator.py) — Bộ giả lập không đầu (`HeadlessPiSimulatorV2`) với 11 kịch bản kiểm chứng + đo telemetry Pi 4.
- [`static/v2_quantity.html`](static/v2_quantity.html) — Giao diện web offline không phụ thuộc CDN.

## Tài liệu liên quan
- [HMI Công nghiệp 3 vai trò & Vận hành 24/7 trên Pi 4](../../docs/software/04-user-interface/hmi-and-ops.md)
