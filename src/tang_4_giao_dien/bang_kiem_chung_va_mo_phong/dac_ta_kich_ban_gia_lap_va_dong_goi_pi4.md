# Đặc tả con: Quy trình Thêm Kịch bản Giả lập & Đóng gói Triển khai Pi 4 (`bang_kiem_chung_va_mo_phong/`)

> Quy trình chuẩn cho phân hệ kiểm chứng đang hoạt động thật, bổ sung cho [`README.md`](README.md), [`scripts/export_rpi4_bundle.py`](scripts/export_rpi4_bundle.py) và [`dac_ta_toi_uu_pi4_va_optical_drift.md`](../../tang_2_logic_va_thi_giac/thi_giac_do_vat/dac_ta_toi_uu_pi4_va_optical_drift.md).

---

## 1. Quy trình Thêm 1 Kịch bản Giả lập Mới (`simulator.py`)

1. Xác định rõ **1 lỗ hổng vật lý hoặc nghiệp vụ duy nhất** cần kiểm chứng (ví dụ: bóng đổ rìa hốc, sương dầu mờ kính, đổi tráo cùng màu).
2. Cài đặt hàm sinh ảnh / tải ảnh mẫu trong [`simulator.py`](simulator.py) và đăng ký vào danh sách kịch bản (`scenario_id` ASCII `snake_case`, `expected_status`, `expected_rotation_allowed`, `expected_fod_count`).
3. Không dùng hằng số magic bỏ qua pipeline thật: mọi kịch bản **phải** chạy xuyên qua đúng chuỗi `rectify → diff → inspect → MaterialVerifierV2 → reconcile_slot_transaction`.
4. Bổ sung assert cho kịch bản mới trong [`tests/test_giao_dien_va_mo_phong.py`](tests/test_giao_dien_va_mo_phong.py) và kiểm tra lại API `/api/v2/sim/run-all`.

---

## 2. Quy trình Đóng gói & Kiểm chứng trên Raspberry Pi 4

```mermaid
flowchart LR
    DEV["May dev: pytest + kiem_toan_ma_nguon.py"] --> BLD["export_rpi4_bundle.py (chan scratch_crops/ & data/)"]
    BLD --> TAR["rpi4_v2_bundle.tar.gz + SHA-256"]
    TAR --> PI["Raspberry Pi 4: bash run_on_rpi4.sh"]
    PI --> REP["Bao cao: 11/11 PASS + p50/p95 ms + RSS MB + SoC C"]
    REP --> UI["Chay thu UI offline: scripts/run_sim_server.py"]
```

- **Quy tắc cách ly dữ liệu khi đóng gói (`export_rpi4_bundle.py`):**
  - Chặn cứng các đường dẫn cấm (`scratch_crops/`, `data/custody.db*`, `data/evidence/`, `.archive/`).
  - Chỉ đính kèm 7 ảnh mẫu `test1` ASCII đã lọc khi truyền cờ `include_real_samples=True`.
  - Mọi bài kiểm thử UI (`static/v2_quantity.html`) **cấm** nhúng bất kỳ URL `http://` hoặc `https://` bên ngoài nào (đảm bảo chạy offline 100% trong xưởng).

---

## 3. Lệnh Chuẩn & Chẩn đoán Nhanh

```powershell
# Chay kiem chung tren may dev
python -m pytest src/tang_4_giao_dien/bang_kiem_chung_va_mo_phong/tests/ -q

# Khoi dong server kiem chung FastAPI (mo http://127.0.0.1:8000/v2-quantity)
python run_server.py
```

| Mã lỗi / Tình huống | Nguyên nhân | Hành động |
| :---: | :--- | :--- |
| `ValueError` khi xuất bundle | Danh sách file nguồn chạm `scratch_crops/` hoặc `data/` | Dừng đóng gói ngay, rà soát lại whitelist |
| `404` trên `/api/v2/sim/run/{id}` | Sai `scenario_id` | Gọi `/api/v2/sim/status` lấy danh sách ID hợp lệ |
| `p95 > 1200 ms` trên Pi 4 | Nhiệt SoC quá cao (throttling) hoặc sai kích thước ảnh chuẩn | Kiểm tra `vcgencmd measure_temp`, xác nhận `800×400 @ 2 px/mm` |

---

## 4. Ma trận Kiểm thử Nghiệm thu (`TC-SIM-*`)

| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-SIM-01` | Chạy `GET /api/v2/sim/run-all` trên desktop và Pi 4 | `11/11` kịch bản khớp trạng thái kỳ vọng và `carousel_rotation_allowed` |
| `TC-SIM-02` | Quét toàn bộ `static/v2_quantity.html` | `0` URL `http://` hoặc `https://` bên ngoài (offline 100%) |
| `TC-SIM-03` | Xuất bundle bằng `export_rpi4_bundle.py` (không bật `include_real_samples`) | File `.tar.gz` không chứa `scratch_crops/`, `custody.db`, hay ảnh nội bộ |
| `TC-SIM-04` | Gọi `/api/v2/quantity/discrepancies/{id}/resolve` thiếu ghi chú | Trả lỗi `400`, không cập nhật sổ cái |
| `TC-SIM-05` | Chạy `run_sim_server.py` ở chế độ headless không cắm camera/PLC | Khởi động sạch, trả `/api/v2/quantity/health` HTTP `200` |
| `TC-SIM-06` | Đối chiếu tốc độ & bộ nhớ Pi 4 theo gói bundle | `p50 <= 600 ms`, `p95 <= 1200 ms`, `RSS <= 250 MB` |
