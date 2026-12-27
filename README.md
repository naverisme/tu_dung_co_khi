# Tủ Dụng cụ Cơ khí Thông minh (Raspberry Pi 4 — 4 Tầng Đồng vị trí)

Hệ thống phần mềm điều khiển, kiểm định thị giác xác định và truy vết trách nhiệm cho tủ dụng cụ cơ khí công nghiệp, tối ưu chạy **24/7 trên Raspberry Pi 4 (ARM64 Linux, Python 3.11–3.12)**.

**Mọi code, cấu hình mẫu, script và bài test của phần nào đều nằm gọn trong chính thư mục của phần đó** (không để rời `config/`, `scripts/`, `tests/` ngoài gốc). Cả `src/` và `docs/` đều đặt tên tiếng Việt không dấu khớp **1-1**:

```text
src/                                    docs/
├── dung_chung/                         ├── 00_kien_truc_tong_the/    (tổng quan + 2 file .drawio)
├── tang_1_phan_cung/       <── 1-1 ──> ├── 01_tang_1_phan_cung/      (PLC, Camera, RFID, Cân)
│   ├── plc/ (+ cấu hình mẫu, tests)
│   ├── camera/ (+ tests)
│   ├── xac_thuc_the/
│   └── cam_bien/
├── tang_2_logic_va_thi_giac/ <─ 1-1 ─> ├── 02_tang_2_logic_va_thi_giac/ (Mượn/Trả, Setup, Thị giác)
│   ├── thi_giac_do_vat/    (+ scripts, tests — kiểm đếm & chống vật giả)
│   ├── thi_giac_khuon_mat/ (+ tests — tùy chọn xác thực phụ)
│   ├── quy_trinh/          (W1 FSM, W2 Setup, W3 Sai lệch, W4 Nhập/Kiểm kê, W5 Người dùng)
│   ├── reconciliation.py
│   └── service.py
├── tang_3_du_lieu_bao_mat/ <── 1-1 ──> ├── 03_tang_3_du_lieu_bao_mat/ (CSDL, RBAC, Mã lỗi)
│   ├── co_so_du_lieu/      (schema_chuan.sql + ERD + Trigger)
│   ├── bao_mat/, bang_chung/
│   ├── ledger.py, profile_store.py
│   └── tests/
└── tang_4_giao_dien/       <── 1-1 ──> ├── 04_tang_4_giao_dien/      (HMI 3 vai trò, 24/7 Ops)
    ├── kiosk_cong_nhan/              (màn hình mượn/trả tại tủ)
    ├── giam_sat_quan_doc/            (sai lệch, giải tỏa, báo cáo)
    ├── ky_su_setup_va_bao_tri/       (Setup Wizard, Live I/O, bảo trì)
    └── bang_kiem_chung_va_mo_phong/  (đang chạy: API, UI offline, SIM Pi 4)
                                        └── quyet_dinh_kien_truc/     (ADR-001 → ADR-005)
```

---

## Tìm nhanh từng phần

| Bạn muốn xem gì? | Mã nguồn | Tài liệu |
| :--- | :--- | :--- |
| **Thuật toán kiểm đếm đồ vật** | [`src/tang_2_logic_va_thi_giac/thi_giac_do_vat/`](src/tang_2_logic_va_thi_giac/thi_giac_do_vat/README.md) | [quy_trinh_setup_va_thi_giac.md](docs/02_tang_2_logic_va_thi_giac/quy_trinh_setup_va_thi_giac.md) |
| **Thị giác khuôn mặt (tùy chọn)** | [`src/tang_2_logic_va_thi_giac/thi_giac_khuon_mat/`](src/tang_2_logic_va_thi_giac/thi_giac_khuon_mat/README.md) | [camera_cam_bien_rfid.md](docs/01_tang_1_phan_cung/camera_cam_bien_rfid.md) |
| **Giao tiếp PLC (Bảo mật • Logic • Lựa chọn)** | [`src/tang_1_phan_cung/plc/`](src/tang_1_phan_cung/plc/README.md) | [giao_tiep_plc.md](docs/01_tang_1_phan_cung/giao_tiep_plc.md) |
| **Camera, đèn LED, RFID/PIN, cảm biến** | [`src/tang_1_phan_cung/`](src/tang_1_phan_cung/README.md) | [camera_cam_bien_rfid.md](docs/01_tang_1_phan_cung/camera_cam_bien_rfid.md) |
| **Quy trình Mượn/Trả & Xử lý mọi lỗi** | [`src/tang_2_logic_va_thi_giac/`](src/tang_2_logic_va_thi_giac/README.md) | [quy_trinh_muon_tra_va_loi.md](docs/02_tang_2_logic_va_thi_giac/quy_trinh_muon_tra_va_loi.md) |
| **CSDL SQLite WAL, RBAC & Mã lỗi E1xx–E5xx** | [`src/tang_3_du_lieu_bao_mat/co_so_du_lieu/`](src/tang_3_du_lieu_bao_mat/co_so_du_lieu/README.md) · [`bao_mat/`](src/tang_3_du_lieu_bao_mat/bao_mat/README.md) | [csdl_va_phan_quyen.md](docs/03_tang_3_du_lieu_bao_mat/csdl_va_phan_quyen.md) · [bang_ma_loi.md](docs/03_tang_3_du_lieu_bao_mat/bang_ma_loi.md) |
| **Giao diện web offline & giả lập Pi 4** | [`src/tang_4_giao_dien/`](src/tang_4_giao_dien/README.md) | [giao_dien_hmi_va_247.md](docs/04_tang_4_giao_dien/giao_dien_hmi_va_247.md) |
| **Sơ đồ tổng thể & Lộ trình phát triển** | [`src/dung_chung/`](src/dung_chung/) | [docs/README.md](docs/README.md) · [docs/LO_TRINH.md](docs/LO_TRINH.md) |

---

## Số liệu Đo thực tế trên Raspberry Pi 4 (ARM64)

- **11 kịch bản giả lập + ảnh thật `test1`:** **`11 / 11` đạt** (`p50 = 471.2 ms`, `p95 = 500.01 ms`).
- **Cấu hình tối ưu (`800×400 @ 2 px/mm`, `t=4`):** `p50 = 550.25 ms / 2 khung`, nắn phẳng AprilTag **`21.35 ms`**, `RSS = 143.6 MB`.

---

## Cài đặt & Chạy Kiểm thử

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
python src/dung_chung/scripts/kiem_toan_ma_nguon.py
```

Chạy máy chủ FastAPI độc lập (`http://127.0.0.1:8000` và `/v2-quantity`):

```powershell
python run_server.py
```

Thư mục dữ liệu runtime của setup mặc định là `runtime_data/vision_setup_profiles` và có thể ghi đè qua biến môi trường `VISION_RUNTIME_DIR`.

> **An toàn dữ liệu:** Nguyên mẫu cũ v1 và các file cấu hình mẫu cũ được cất tại `.archive/legacy_v1_prototype/` trên máy cục bộ (không đẩy lên GitHub, vẫn giữ trong lịch sử commit `4d4a7e7`). Không commit `data/custody.db*`, `data/evidence/`, `data/images_data/`, `scratch_crops/`, `runtime_data/`, `.archive/`.
