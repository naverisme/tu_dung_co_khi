# Bản đồ Tài liệu · Tủ Dụng cụ Cơ khí Thông minh (Raspberry Pi 4)

Cây tài liệu khớp **1-1 với `src/`** theo 4 tầng tiếng Việt không dấu để tra cứu và mở rộng không bị lạc.

| Tầng / Nhóm | Tài liệu | Nội dung chính |
| :--- | :--- | :--- |
| **Lộ trình công việc** | [LO_TRINH.md](LO_TRINH.md) | Checklist tiến độ từng tầng từ lõi hiện tại đến chạy 24/7 trên Pi 4 |
| **00. Kiến trúc tổng thể** | [tong_quan_he_thong.md](00_kien_truc_tong_the/tong_quan_he_thong.md)<br>[industrial_cabinet_architecture.drawio](00_kien_truc_tong_the/so_do/industrial_cabinet_architecture.drawio)<br>[plc_layer_architecture.drawio](00_kien_truc_tong_the/so_do/plc_layer_architecture.drawio) | Bản đồ 4 tầng + 8 mặt phẳng, 6 luật liên kết cứng, 2 file sơ đồ gốc `.drawio` |
| **01. Tầng 1 — Phần cứng** | [giao_tiep_plc.md](01_tang_1_phan_cung/giao_tiep_plc.md)<br>[camera_cam_bien_rfid.md](01_tang_1_phan_cung/camera_cam_bien_rfid.md) | PLC (Bảo mật • Logic • Lựa chọn), bản đồ thanh ghi, Camera, RFID, LoadCell |
| **02. Tầng 2 — Logic & Thị giác** | [quy_trinh_muon_tra_va_loi.md](02_tang_2_logic_va_thi_giac/quy_trinh_muon_tra_va_loi.md)<br>[quy_trinh_setup_va_thi_giac.md](02_tang_2_logic_va_thi_giac/quy_trinh_setup_va_thi_giac.md) | Lý thuyết phiên, quy trình Mượn/Trả, ma trận xử lý mọi lỗi, Setup & Thị giác |
| **03. Tầng 3 — Dữ liệu & Bảo mật** | [csdl_va_phan_quyen.md](03_tang_3_du_lieu_bao_mat/csdl_va_phan_quyen.md)<br>[bang_ma_loi.md](03_tang_3_du_lieu_bao_mat/bang_ma_loi.md) | 1 SQLite WAL (`synchronous=FULL`), RBAC 4 vai trò, Audit chuỗi băm, mã lỗi `E1xx–E5xx` |
| **04. Tầng 4 — Giao diện & 24/7** | [giao_dien_hmi_va_247.md](04_tang_4_giao_dien/giao_dien_hmi_va_247.md) | HMI 3 vai trò (Qt6 vs Kiosk), vận hành 24/7 trên Pi 4 |
| **Quyết định Kiến trúc** | [0001_quyet_dinh_kien_truc.md](quyet_dinh_kien_truc/0001_quyet_dinh_kien_truc.md) | `ADR-001` đến `ADR-005` |

Mọi ranh giới giữa 4 tầng, sự tách biệt `thi_giac_do_vat/` vs `thi_giac_khuon_mat/`, **và việc 100% thư mục chức năng (19/19) đều có `README.md` đặc tả 6 mục + sơ đồ Mermaid** được kiểm tra tự động bằng [`src/dung_chung/tests/test_ranh_gioi_kien_truc.py`](../src/dung_chung/tests/test_ranh_gioi_kien_truc.py).
