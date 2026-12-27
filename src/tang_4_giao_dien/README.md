# Tầng 4 — Giao diện Tương tác & Mô phỏng (`tang_4_giao_dien/`)

Tầng rìa ngoài cùng kết nối người dùng và bộ giả lập Pi 4 với 3 tầng lõi bên trong. Sau này gắn Native HMI (`PySide6/Qt6`) ngay tại đây mà không sửa Tầng 1–3.

- `app.py` — Ứng dụng FastAPI độc lập chạy nhẹ trên Raspberry Pi 4.
- `api.py` — Endpoint kiểm soát số lượng (`/api/v2/quantity/*`).
- `sim_api.py` & `simulator.py` — Bộ giả lập 11 kịch bản + đo telemetry Pi 4.
- `static/v2_quantity.html` — Giao diện web offline không phụ thuộc CDN.
- `scripts/` — `run_sim_server.py` (chạy server giả lập) và `export_rpi4_bundle.py` (đóng gói bundle Pi 4).
- `tests/` — `test_giao_dien_va_mo_phong.py`.

Tài liệu: [HMI Công nghiệp & Vận hành 24/7 trên Pi 4](../../docs/04_tang_4_giao_dien/giao_dien_hmi_va_247.md).
