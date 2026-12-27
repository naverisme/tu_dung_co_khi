# Đặc tả Kho Ảnh Bằng chứng & Xoay vòng Đĩa (`src/tang_3_du_lieu_bao_mat/bang_chung/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Quản lý lưu trữ ảnh `BEFORE`, `AFTER`, `OVERLAY`, `SETUP_CALIB`, `DRY_RUN` ngoài ổ đĩa kèm mã băm SHA-256 và chính sách tự dọn đĩa để Pi 4 chạy 24/7 không bao giờ chết vì đầy thẻ nhớ.
- **Ranh giới:** Không lưu nhị phân ảnh trong SQLite; chỉ ghi metadata (`rel_path`, `sha256`, `size_bytes`, `retention_class`) vào bảng `evidence_files`.

## 2. Đặc tính & Hợp đồng Dữ liệu
- **Cấu trúc đường dẫn:** `evidence/YYYY/MM/DD/<tray_id>/<evidence_id>.jpg` (chống quá tải 1 thư mục).
- **3 hạng lưu trữ (`retention_class`):**
  - `PASS_30D` — giao dịch bình thường, giữ 30 ngày, **ưu tiên xóa cũ nhất trước khi đĩa `> 80%`**.
  - `INCIDENT_180D` — giao dịch có sai lệch/lỗi, giữ tối thiểu 180 ngày.
  - `LEGAL_HOLD` — khóa vĩnh viễn cho sự cố đang điều tra.

## 3. Logic Cốt lõi
1. **Ghi nguyên tử + Checksum:** ghi file tạm `.tmp` → `fsync` → đổi tên nguyên tử → lưu SHA-256 vào DB.
2. **Xác minh trước khi hiển thị:** khi Quản đốc mở ảnh kiểm tra, kiểm tra lại SHA-256 file trên đĩa trước khi trả về.
3. **Bảo vệ ảnh sai lệch chưa giải tỏa:** tác vụ dọn đĩa **cấm tuyệt đối** xóa ảnh thuộc `INCIDENT_180D` / `LEGAL_HOLD` hoặc gắn với phiếu `discrepancies.status == 'OPEN'`.

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    IMG["Khung hinh + SHA-256"] --> SAVE["Ghi file tam -> rename nguyen tu"]
    SAVE --> DB["Luu metadata + retention_class"]
    DISK{"Dia dung > 80%?"} -->|"Co"| PURGE["Xoa anh PASS_30D cu nhat (Bo qua INCIDENT/OPEN)"]
    DISK -->|"Khong"| IDLE["Giu nguyen"]
    PURGE --> WARN{"Van < 10% trong?"}
    WARN -->|"Co"| E501["Bao E501 tren /health/ready=503"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E501` | Dung lượng đĩa trống `< 10%` | Chặn mở phiên mới, trả `/health/ready=503` |
| `E502` | File ảnh bị mất hoặc sai SHA-256 | Từ chối hiển thị, ghi cảnh báo nghiêm trọng vào `audit_logs` |

## 6. Cấu trúc File & Kiểm chứng
- `__init__.py` — khung mở rộng cho Giai đoạn 2 ([LO_TRINH.md](../../../docs/LO_TRINH.md)).
- Kết hợp với `../profile_store.py` (đã có test phát hiện sửa lén `checksum` trong `../tests/test_du_lieu_va_profile.py`).
