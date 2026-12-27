# Bảng Kiểm chứng & Mô phỏng (`bang_kiem_chung_va_mo_phong/`)

Phân hệ **đang chạy hoạt động thực tế** dùng để kiểm chứng thuật toán, chạy 11 kịch bản giả lập không cần camera/PLC và đóng gói triển khai thử trên Raspberry Pi 4.

- `api.py` — API kiểm soát số lượng (`/api/v2/quantity/*`).
- `sim_api.py` & `simulator.py` — API và bộ giả lập `HeadlessPiSimulatorV2` (11 kịch bản + đo telemetry Pi 4).
- `static/v2_quantity.html` — Giao diện web kiểm chứng offline (không dùng CDN).
- `scripts/run_sim_server.py` — Chạy server giả lập trên LAN.
- `scripts/export_rpi4_bundle.py` — Đóng gói bundle gọn nhẹ (`tar.gz`) cho Raspberry Pi 4.
- `tests/test_giao_dien_va_mo_phong.py` — 8 ca kiểm thử API, UI offline, đóng gói bundle và bộ giả lập.
