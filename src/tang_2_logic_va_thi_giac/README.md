# Tầng 2 — Logic Vận hành & Thị giác (`tang_2_logic_va_thi_giac/`)

Thị giác được tách rạch ròi làm **2 thư mục độc lập** (`thi_giac_do_vat/` và `thi_giac_khuon_mat/`), mỗi phần tự giữ code, script benchmark và test riêng:

- [`thi_giac_do_vat/`](thi_giac_do_vat/README.md) — **Toàn bộ thuật toán kiểm đếm đồ vật, chống bóng đổ, chống đổi tráo & chống vật giả**, kèm `scripts/` benchmark và `tests/test_thi_giac_do_vat.py`.
- [`thi_giac_khuon_mat/`](thi_giac_khuon_mat/README.md) — Kênh xác thực khuôn mặt tùy chọn (mặc định tắt, chạy tuần tự khi cửa đóng), kèm `tests/test_thi_giac_khuon_mat.py`.
- [`quy_trinh/`](quy_trinh/) — Khung mở rộng `W1 Mượn/Trả FSM`, `W2 Setup`, `W3 Sai lệch`.
- [`reconciliation.py`](reconciliation.py) — Đối soát bảo toàn 3 chiều (`Sổ cái ↔ Trước ↔ Sau`) & lượng tử hóa `BULK_BIN`.
- [`service.py`](service.py) — Bộ điều phối kiểm soát số lượng (`QuantityControlServiceV2`).

Tài liệu: [Quy trình Mượn/Trả & Lỗi](../../docs/02_tang_2_logic_va_thi_giac/quy_trinh_muon_tra_va_loi.md) · [Setup & Thị giác đa tầng](../../docs/02_tang_2_logic_va_thi_giac/quy_trinh_setup_va_thi_giac.md).
