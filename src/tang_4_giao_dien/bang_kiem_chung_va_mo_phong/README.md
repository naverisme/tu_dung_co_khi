# Đặc tả Bảng Kiểm chứng & Mô phỏng (`src/tang_4_giao_dien/bang_kiem_chung_va_mo_phong/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Phân hệ **đang hoạt động thực tế** dùng để kiểm chứng thuật toán, chạy 11 kịch bản giả lập không cần camera/PLC, xem giao diện web offline và đóng gói triển khai thử trên Raspberry Pi 4.
- **Ranh giới:** Chỉ dùng cho kiểm chứng và demo; khi đưa lên tủ thật sẽ khóa quyền và tách sang các màn hình vai trò riêng (`kiosk_cong_nhan/`, `giam_sat_quan_doc/`, `ky_su_setup_va_bao_tri/`).

## 2. Đặc tính & Hợp đồng Dữ liệu
- **API kiểm soát số lượng (`api.py`):** `/api/v2/quantity/health`, `profiles`, `transactions`, `trays/{id}`, `discrepancies/{id}/resolve`, `bulk-reconcile`.
- **API giả lập (`sim_api.py`):** `/api/v2/sim/status`, `run/{scenario_id}`, `run-all`, `reset`.
- **Giao diện offline (`static/v2_quantity.html`):** không chứa bất kỳ URL `http://` hay `https://` bên ngoài nào.

## 3. Logic Cốt lõi
1. **11 kịch bản chuẩn:** 9 kịch bản AprilTag tổng hợp (`borrow_clean`, `multi_borrow_return`, `cast_shadow_empty`, `cardboard_spoof_return`, `stealth_swap_static`, `pre_open_tampering`, `tilted_hazard_spillover`, `fod_loose_bolt`, `thru_beam_z_blocked`) + 2 kịch bản ảnh xưởng thật `test1`.
2. **Đóng gói sạch cho Pi 4 (`export_rpi4_bundle.py`):** chặn cứng `scratch_crops/` và `data/` trong danh sách file nguồn, chỉ nhúng 7 ảnh mẫu `test1` ASCII khi bật cờ `include_real_samples=True`.
3. **Đo telemetry thật trên Pi 4:** platform, OpenCV, CPU, RAM, nhiệt độ SoC (`vcgencmd`), `/dev/video*`.

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    EXP["scripts/export_rpi4_bundle.py"] --> TAR["rpi4_v2_bundle.tar.gz"]
    TAR --> PI["Raspberry Pi 4: bash run_on_rpi4.sh"]
    PI --> TEST["pytest + benchmark_rpi4.py + 11 kich ban"]
    TEST --> UI["scripts/run_sim_server.py -> v2_quantity.html"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `404` | Không tìm thấy khay / kịch bản / phiếu sai lệch | Trả JSON lỗi chuẩn từ FastAPI |
| `400` | Dữ liệu giải tỏa thiếu ghi chú hoặc sai hành động | Từ chối ghi DB |
| `ValueError` | Cố đóng gói đường dẫn cấm (`scratch_crops/`, `data/`) | Dừng xuất bundle ngay lập tức |

## 6. Cấu trúc File & Kiểm chứng
- `api.py` · `sim_api.py` · `simulator.py` · `static/v2_quantity.html`
- `scripts/`: `run_sim_server.py`, `export_rpi4_bundle.py`
- `tests/test_giao_dien_va_mo_phong.py` — 8 ca kiểm thử API, UI offline, bundle và 11 kịch bản giả lập.
- Chạy server kiểm chứng: `python run_server.py` (mở `http://127.0.0.1:8000/v2-quantity`).
- Đặc tả con mức phát triển: [`dac_ta_kich_ban_gia_lap_va_dong_goi_pi4.md`](dac_ta_kich_ban_gia_lap_va_dong_goi_pi4.md) (`TC-SIM-01..06`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`kich_ban_gia_lap/`](kich_ban_gia_lap/README.md) — Quản lý và bổ sung kịch bản kiểm chứng không cần phần cứng thật.
- [`giao_dien_kiem_chung/`](giao_dien_kiem_chung/README.md) — Giao diện web offline chạy thử nghiệm và xem trực quan kết quả.
- [`dong_goi_trien_khai_pi4/`](dong_goi_trien_khai_pi4/README.md) — Đóng gói sạch chạy thử trên Raspberry Pi 4, chặn dữ liệu nội bộ.
