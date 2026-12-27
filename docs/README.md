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

## Danh mục 10 Đặc tả Con Mức Phát triển (`dac_ta_*.md` + 65+ ca `TC-*`)

| Tầng | Đặc tả con | Mã kiểm thử |
| :---: | :--- | :---: |
| **T1** | [`plc/dac_ta_plc_worker_va_giao_thuc.md`](../src/tang_1_phan_cung/plc/dac_ta_plc_worker_va_giao_thuc.md) | `TC-PLC-01..08` |
| **T1** | [`camera/dac_ta_chup_dong_bo_va_kiem_dinh_anh.md`](../src/tang_1_phan_cung/camera/dac_ta_chup_dong_bo_va_kiem_dinh_anh.md) | `TC-CAM-01..06` |
| **T1** | [`xac_thuc_the/dac_ta_doc_the_rfid_qr_pin.md`](../src/tang_1_phan_cung/xac_thuc_the/dac_ta_doc_the_rfid_qr_pin.md) | `TC-ID-01..05` |
| **T1** | [`cam_bien/dac_ta_loadcell_va_giam_sat_ups.md`](../src/tang_1_phan_cung/cam_bien/dac_ta_loadcell_va_giam_sat_ups.md) | `TC-SEN-01..06` |
| **T2** | [`quy_trinh/dac_ta_w1_session_fsm.md`](../src/tang_2_logic_va_thi_giac/quy_trinh/dac_ta_w1_session_fsm.md) | `TC-W1-01..10` |
| **T2** | [`quy_trinh/dac_ta_w2_setup_va_w3_ngoai_le.md`](../src/tang_2_logic_va_thi_giac/quy_trinh/dac_ta_w2_setup_va_w3_ngoai_le.md) | `TC-W2-01..06`, `TC-W3-01..06` |
| **T2** | [`thi_giac_do_vat/dac_ta_toi_uu_pi4_va_optical_drift.md`](../src/tang_2_logic_va_thi_giac/thi_giac_do_vat/dac_ta_toi_uu_pi4_va_optical_drift.md) | `TC-VIS-01..06` |
| **T3** | [`co_so_du_lieu/dac_ta_migration_va_backup_247.md`](../src/tang_3_du_lieu_bao_mat/co_so_du_lieu/dac_ta_migration_va_backup_247.md) | `TC-DB-01..06` |
| **T3** | [`bao_mat/dac_ta_xac_thuc_rbac_va_audit_chain.md`](../src/tang_3_du_lieu_bao_mat/bao_mat/dac_ta_xac_thuc_rbac_va_audit_chain.md) | `TC-SEC-01..08` |
| **T4** | [`dac_ta_hmi_va_van_hanh_247_pi4.md`](../src/tang_4_giao_dien/dac_ta_hmi_va_van_hanh_247_pi4.md) | `TC-OPS-01..08` |

Mọi ranh giới giữa 4 tầng, sự tách biệt `thi_giac_do_vat/` vs `thi_giac_khuon_mat/`, **và việc 100% thư mục chức năng (19/19) đều có `README.md` đặc tả 6 mục + sơ đồ Mermaid** được kiểm tra tự động bằng [`src/dung_chung/tests/test_ranh_gioi_kien_truc.py`](../src/dung_chung/tests/test_ranh_gioi_kien_truc.py).
