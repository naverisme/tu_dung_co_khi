# Đặc tả con: Quy trình Chuẩn hóa Hợp đồng Dữ liệu & Kiểm toán Kiến trúc (`dung_chung/`)

> Quy trình phát triển bắt buộc khi thêm kiểu dữ liệu, thêm mã lỗi mới hoặc mở rộng thư mục trong `src/`, bổ sung cho [`README.md`](README.md).

---

## 1. Quy trình Thêm Hợp đồng Dữ liệu (`types.py`)

1. **Nguyên tắc:** Mọi bản tin đi qua biên giới giữa 2 tầng **bắt buộc** dùng `@dataclass(frozen=True)` hoặc `Enum` trong [`types.py`](types.py). Không truyền `dict` tự do làm mất kiểm tra kiểu và dễ bị sửa ngầm trong bộ nhớ.
2. **Trình tự 4 bước:**
   - Khai báo lớp mới với type hints đầy đủ (chỉ dùng thư viện chuẩn Python — **cấm** import `cv2`, `fastapi`, `sqlite3`, hoặc các tầng `tang_1..tang_4` trong `types.py` nếu không thực sự bắt buộc; ưu tiên dữ liệu thuần / `np.ndarray` chỉ ở chỗ đã quy định).
   - Export đúng tên lớp trong `__init__.py` (giữ đồng bộ 1-1).
   - Cập nhật bộ kiểm thử tiêu thụ hợp đồng ở tầng sở hữu (không phá vỡ tương thích ngược của `TrayProfileV2` đã lưu trên đĩa — nếu thêm trường mới phải có giá trị mặc định an toàn).
   - Chạy kiểm toán `python src/dung_chung/scripts/kiem_toan_ma_nguon.py` và `python -m pytest -q`.

---

## 2. Quy trình Thêm Mã lỗi Chuẩn (`error_codes.py`)

| Dải mã | Phân hệ sở hữu | Quy tắc đặt mã |
| :---: | :--- | :--- |
| `E1xx` | Thị giác & Đối soát | Lỗi ảnh, hình học, vật liệu, dị vật |
| `E2xx` | PLC & Phần cứng | Lỗi an toàn cứng, cảm biến, kết nối, Readback |
| `E3xx` | Bảo mật & RBAC | Xác thực, `Re-Auth`, `Local-Only`, tự duyệt lỗi |
| `E4xx` | Quy trình FSM (`W1–W5`) | Khóa phiên, timeout cửa, sập nguồn giữa phiên |
| `E5xx` | Lưu trữ & Ops 24/7 | Đĩa đầy, checksum sai, giờ hệ thống `RTC` lệch |

- **Bắt buộc đồng bộ 3 nơi trong cùng 1 commit:** [`error_codes.py`](error_codes.py) ↔ [`docs/03_tang_3_du_lieu_bao_mat/bang_ma_loi.md`](../../docs/03_tang_3_du_lieu_bao_mat/bang_ma_loi.md) ↔ bảng `## 5. Xử lý Lỗi` của thư mục sở hữu.

---

## 3. Luồng Kiểm soát Chất lượng Tự động trước khi Merge / Push

```mermaid
flowchart LR
    CHG["Sua code / them module / sua tai lieu"] --> AST["1. kiem_toan_ma_nguon.py (AST)"]
    AST -->|"0 loi cu phap, 0 import thua, 0 trung route"| FIT["2. test_ranh_gioi_kien_truc.py"]
    FIT -->|"Dung 5 thu muc goc, 0 import nguoc tang"| DOC["3. Kiem tra README 6 muc + link + dac_ta_*.md"]
    DOC -->|"PASS"| PUSH["Duoc phep commit & push"]
    AST -->|"Co van de"| FIX["Sua triet de truoc khi chay tiep"]
    FIT -->|"Vi pham"| FIX
    DOC -->|"Link gay / ten cu"| FIX
```

- **Quy tắc đặt tên:** mọi thư mục/file mới dưới `src/` và `docs/` dùng tiếng Việt không dấu ASCII (`snake_case`). Script đặt trong `scripts/` để không che thư viện chuẩn Python (ví dụ từng bị `types.py` che `stdlib types`).

---

## 4. Ma trận Kiểm thử & Rà soát (`TC-COM-*`)

| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-COM-01` | Thêm `import src.tang_4_giao_dien` vào `dung_chung/types.py` | `test_four_layer_acyclic_and_vision_separation_rules` báo đỏ ngay |
| `TC-COM-02` | Tạo thư mục mới trong `src/` thiếu `README.md` 6 mục hoặc Mermaid | `test_every_src_module_folder_has_complete_vietnamese_spec` báo đỏ |
| `TC-COM-03` | Viết link Markdown tương đối trỏ tới file không tồn tại | `test_no_broken_relative_markdown_links` báo chính xác file và target hỏng |
| `TC-COM-04` | Chứa tên kiến trúc cũ đã loại bỏ trong bất kỳ file `.md` nào | `test_no_stale_legacy_references_in_docs` chặn ngay |
| `TC-COM-05` | Chạy `kiem_toan_ma_nguon.py` trên toàn bộ `src/` | `0` lỗi cú pháp, `0` trùng route, `0` hàm trùng, `0` import thừa |
| `TC-COM-06` | Tạo lại thư mục `config/`, `scripts/`, hoặc `tests/` rời ở gốc repo | `test_src_only_contains_four_vietnamese_layers_and_shared` báo lỗi ngay |
