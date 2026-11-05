# Tổng quan & Mục tiêu cốt lõi · Hệ thống Tủ lưu trữ Vertical Carousel

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `01-product` |
| **Phạm vi áp dụng** | Toàn hệ thống Tủ xoay lưu trữ vật tư thông minh (Vertical Carousel Storage System) |
| **Mã định danh liên quan** | `GOAL-001`, `GOAL-002`, `GOAL-003`, `GOAL-004`, `GOAL-005` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống (Tùng - Cơ điện, Vũ - AI/Data, Nghị - Nhận diện, Hải - Thiết kế, Hiền - Đo kiểm) |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Mục đích tài liệu

Tài liệu này xác lập lý do tồn tại, bối cảnh bài toán, chân dung người thụ hưởng và các mục tiêu kỹ nghệ định lượng của Hệ thống Tủ lưu trữ tự động Vertical Carousel. Đây là kim chỉ nam để đánh giá mọi quyết định kiến trúc, yêu cầu chức năng và bài kiểm thử nghiệm thu của toàn bộ dự án.

---

## 2. Bối cảnh & Bài toán kỹ thuật

Trong các phân xưởng cơ khí chế tạo, bảo trì hàng không hoặc nhà máy sản xuất tự động, việc quản lý công cụ dụng cụ (Hand tools: tua vít, cờ lê lực, dưỡng kiểm, đầu khẩu...) thường đối mặt với các tổn thất nghiêm trọng:
1. **Thất thoát và quên trả dụng cụ (FOD - Foreign Object Debris):** Dụng cụ bị để quên trong khoang máy bay, robot hoặc dây chuyền sản xuất gây tai nạn kỹ thuật nghiêm trọng.
2. **Sai lệch tồn kho do ghi chép thủ công:** Sổ sách ghi nhận không khớp với thực tế trong tủ; mất hàng giờ đồng hồ mỗi ca để kiểm kê.
3. **Thao tác chậm chạp và không an toàn:** Công nhân phải đi lại tìm kiếm qua nhiều ngăn tủ phân tán; cơ cấu cửa hoặc tủ xoay cơ khí truyền thống có nguy cơ kẹp tay hoặc trượt rơi tải trọng lệch.
4. **Tranh cãi trách nhiệm:** Khi mất mát dụng cụ, không có bằng chứng khách quan (hình ảnh thời gian thực, dữ liệu nhận diện khuôn mặt người mượn) để truy xuất nguyên nhân.

Hệ thống **Tủ lưu trữ tự động Vertical Carousel (Smart Tool Carousel)** tích hợp cơ chế xoay tầng khay tự động điều khiển bởi PLC và Servo công nghiệp, kết hợp máy tính nhúng Raspberry Pi, hệ thống thị giác máy tính nhận diện khuôn mặt công nhân và camera kiểm đếm Poka-Yoke trong khay, giải quyết triệt để các bài toán trên.

---

## 3. Chân dung người dùng (Personas)

| Vai trò | Tác nhân chính | Nhu cầu cốt lõi | Điểm chạm hệ thống |
|---|---|---|---|
| **Công nhân cơ khí / Thợ bảo trì** | Người vận hành trực tiếp | Mượn và trả dụng cụ nhanh chóng (< 60s/lượt), thao tác mượt mà, không phải ghi sổ tay, được hướng dẫn vị trí trực quan. | Màn hình cảm ứng HMI Kiosk, Camera 1 (khuôn mặt), Cửa khoang lấy hàng tự động. |
| **Quản đốc phân xưởng (Workshop Supervisor)** | Người quản lý vận hành | Nắm bắt chính xác trạng thái tồn kho thời gian thực; phê duyệt/xác minh các ca kiểm đếm sai lệch; cấp phát hoặc thu hồi quyền truy cập của nhân sự. | Giao diện Quản trị viên (HMI Admin / Web UI), Báo cáo đối soát sai lệch. |
| **Kỹ sư bảo trì cơ điện / An toàn hệ thống** | Kỹ sư vận hành hệ thống | Giám sát trạng thái thiết bị (Servo, PLC, Cảm biến, Mành quang); xử lý sự cố kẹt cơ khí, căn chỉnh Home, khôi phục sau E-STOP an toàn. | Bảng điều khiển vật lý (Nút START, E-STOP), Đèn tháp tín hiệu, Bảng trạng thái I/O PLC. |

---

## 4. Danh mục mục tiêu kỹ nghệ cốt lõi (Core System Goals)

```mermaid
graph TD
    GOAL_001["GOAL-001: Tự động hóa truy xuất vật tư"] --> REQ_RETRIEVAL["Tối ưu thời gian gọi khay & bảo toàn cơ cấu"]
    GOAL_002["GOAL-002: Xác thực sinh trắc học & Phân quyền"] --> REQ_AUTH["Khóa quyền truy cập theo khuôn mặt"]
    GOAL_003["GOAL-003: Giám sát tồn kho Poka-Yoke bằng AI"] --> REQ_VISION["Kiểm đếm 2 lớp: Chụp trước & Chụp sau"]
    GOAL_004["GOAL-004: An toàn cơ điện & Bảo toàn tải trọng"] --> REQ_SAFETY["Khóa liên động cửa, mành quang, phanh giữ tải"]
    GOAL_005["GOAL-005: Xử lý ngoại lệ minh bạch - Phương án A"] --> REQ_RECOVERY["Cô lập giao dịch sai lệch, lưu CHỜ XÁC MINH"]
```

### Chi tiết các mục tiêu định lượng:

* **`GOAL-001` · Tự động hóa gọi và định vị khay chứa chính xác**  
  Hệ thống phải tự động điều khiển cơ cấu tủ xoay Servo di chuyển đưa khay vật tư được chỉ định về đúng cửa thao tác trong thời gian trung bình dưới 15 giây cho một lượt di chuyển, với độ lệch dừng cơ khí trong giới hạn cho phép $\le \pm 2\text{ mm}$.

* **`GOAL-002` · Xác thực danh tính sinh trắc học và kiểm soát trách nhiệm mượn/trả**  
  100% các phiên làm việc phải được xác thực danh tính công nhân bằng Camera 1 (Face Recognition). Tỷ lệ nhận diện sai (FAR) $< 0.1\%$, thời gian phản hồi xác thực $< 2.0\text{ giây}$. Chỉ cấp quyền mở cửa khi phiên làm việc hợp lệ.

* **`GOAL-003` · Đối soát tồn kho Poka-Yoke bằng thị giác máy tính khép kín**  
  Mọi thao tác mượn/trả vật tư đều phải trải qua chu trình kiểm đếm 2 lớp: chụp ảnh hiện trạng lòng khay TRƯỚC KHI mở cửa và SAU KHI đóng cửa. Phân tách dứt khoát 3 trạng thái kết quả: `KHỚP`, `SAI LỆCH`, và `KHÔNG XÁC ĐỊNH`.

* **`GOAL-004` · Bảo đảm an toàn tuyệt đối cho người và thiết bị (Safety Interlock & Load Retention)**  
  Tuyệt đối không cho phép cơ cấu carousel chuyển động khi cửa thao tác chưa được xác nhận đóng 100%. Đảm bảo cơ chế chống kẹp tay khi đóng cửa. Cơ cấu phanh từ servo và mạch hãm phải giữ cứng tải lệch tâm khi mất nguồn đột ngột, chống trượt rơi tự do.

* **`GOAL-005` · Cơ chế kiểm soát sai sót theo Phương án A (Fail-Safe Incident Isolation)**  
  Khi phát hiện sai lệch số lượng vật tư sau thao tác, cho phép người dùng sửa sai đúng 1 lượt. Nếu vẫn sai lệch sau lượt sửa: lập tức DỪNG PHIÊN, KHÔNG tự động chuyển khay tiếp theo, KHÔNG tự động quay về Home, giữ nguyên hiện trạng vật lý an toàn và ghi nhận bản ghi giao dịch ở trạng thái `CHỜ XÁC MINH` kèm ảnh đối chiếu để Quản đốc xử lý.

---

## 5. Ma trận tham chiếu & Truy vết liên quan

| Mã mục tiêu | Tên gọi tóm lược | Liên kết yêu cầu hệ thống | Liên kết ca kiểm chứng |
|:---:|---|---|---|
| **`GOAL-001`** | Tự động hóa gọi khay | `[REQ-FR-004](../03-requirements/srs.md#req-fr-004)`, `[REQ-NFR-001](../03-requirements/srs.md#req-nfr-001)` | `[TC-MOV-001](../06-verification/acceptance-tests.md#tc-mov-001)` |
| **`GOAL-002`** | Xác thực khuôn mặt & Phân quyền | `[REQ-FR-001](../03-requirements/srs.md#req-fr-001)`, `[REQ-FR-002](../03-requirements/srs.md#req-fr-002)` | `[TC-AUTH-001](../06-verification/acceptance-tests.md#tc-auth-001)` |
| **`GOAL-003`** | Giám sát thị giác Poka-Yoke | `[REQ-FR-006](../03-requirements/srs.md#req-fr-006)`, `[REQ-FR-007](../03-requirements/srs.md#req-fr-007)` | `[TC-VIS-001](../06-verification/acceptance-tests.md#tc-vis-001)` |
| **`GOAL-004`** | An toàn cơ điện & Giữ tải | `[REQ-NFR-002](../03-requirements/srs.md#req-fr-002)`, `[REQ-FR-005](../03-requirements/srs.md#req-fr-005)` | `[TC-SAF-001](../06-verification/acceptance-tests.md#tc-saf-001)` |
| **`GOAL-005`** | Xử lý sai lệch theo Phương án A | `[REQ-FR-008](../03-requirements/srs.md#req-fr-008)`, `[REQ-FR-009](../03-requirements/srs.md#req-fr-009)` | `[TC-EXC-001](../06-verification/acceptance-tests.md#tc-exc-001)` |

---

## 6. Giới hạn & Ràng buộc không áp dụng

1. Hệ thống không phục vụ mục đích lưu trữ các chất lỏng hóa chất dễ cháy nổ hoặc vật tư có khối lượng vượt quá tải trọng định mức của khung khay cơ khí (tải trọng tối đa mỗi khay do đội cơ khí kiểm tra thực tế, dự kiến $\le 15\text{ kg/khay}$).
2. Hệ thống thị giác máy tính không thay thế hoàn toàn cân điện tử định lượng đối với các linh kiện siêu nhỏ rời rạc (bulong, ốc vít số lượng hàng trăm con đổ đống); phiên bản này tập trung vào dụng cụ cơ khí nguyên chiếc có hình dạng hình học xác định (cờ lê, mỏ lết, tua vít, kìm, panme...).
