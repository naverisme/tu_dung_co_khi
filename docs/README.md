# Bộ Tài liệu Kỹ thuật Chuẩn · Hệ thống Tủ lưu trữ Tự động Vertical Carousel

| Thuộc tính | Chi tiết |
| --- | --- |
| **Mục tiêu bộ tài liệu** | Chuẩn hóa toàn diện hồ sơ kỹ thuật hệ thống từ bài toán, yêu cầu, kiến trúc tới kế hoạch triển khai và kiểm chứng theo chuẩn 8 Trụ Cột DCA |
| **Phạm vi phiên bản** | MVP v1.0 (Tủ xoay lưu trữ dụng cụ thông minh Poka-Yoke) |
| **Tiêu chuẩn áp dụng** | DCA 8 Trụ Cột Kỹ Nghệ (Profile `standard-v2`), C4 Model, OMG UML / BPMN, ISO/IEC/IEEE 42010 |
| **Trạng thái** | Dự thảo hoàn chỉnh · Sẵn sàng lập trình (Ready for Coding) |
| **Ngày cập nhật** | 2026-11-05 |

---

## Danh mục 8 Trụ Cột Kỹ Nghệ Hệ thống

| STT | Trụ Cột Kỹ Nghệ | Nội dung tóm lược | Hồ sơ chi tiết trong Slot |
|:---:|---|---|---|
| **01** | **Định nghĩa sản phẩm** | Chân dung người dùng, bài toán chống thất thoát công cụ (FOD), phạm vi phiên bản MVP v1.0 và 5 mục tiêu cốt lõi định lượng (`GOAL-001` đến `GOAL-005`). | [01-product/](01-product/)<br>• [Tổng quan & Mục tiêu](01-product/overview.md)<br>• [Phạm vi & Giới hạn](01-product/scope.md)<br>• [Bảng thuật ngữ chuẩn](01-product/glossary.md) |
| **02** | **Ngữ cảnh & Kịch bản sử dụng** | Sơ đồ ngữ cảnh C4 Context, tác nhân ngoại vi, 8 ca sử dụng chi tiết (`UC-001` đến `UC-008`) và luồng phối hợp đa làn Swimlanes. | [02-scenarios/](02-scenarios/)<br>• [Ngữ cảnh hệ thống](02-scenarios/context.md)<br>• [Ca sử dụng chi tiết](02-scenarios/use-cases.md)<br>• [Luồng quy trình hoạt động](02-scenarios/workflows.md) |
| **03** | **Đặc tả yêu cầu** | 10 yêu cầu chức năng (`REQ-FR-xxx`), 5 yêu cầu phi chức năng (`REQ-NFR-xxx`), 10 quy tắc nghiệp vụ (`BR-xxx`), bảng quyết định DMN và ma trận phân quyền RBAC. | [03-requirements/](03-requirements/)<br>• [Đặc tả yêu cầu SRS](03-requirements/srs.md)<br>• [Quy tắc nghiệp vụ & DMN](03-requirements/business-rules.md)<br>• [Ma trận phân quyền RBAC](03-requirements/permissions.md) |
| **04** | **Thiết kế trải nghiệm / Vận hành** | Điểm chạm vật lý (HMI, đèn tháp, còi báo), wireframe màn hình Kiosk HMI (`UI-SCR-xxx`), bản đồ điều hướng và máy trạng thái tương tác. | [04-experience/](04-experience/)<br>• [Điểm chạm & Màn hình](04-experience/screens.md)<br>• [Luồng điều hướng giao diện](04-experience/navigation.md)<br>• [Trạng thái tương tác & Phản hồi](04-experience/interaction-states.md) |
| **05** | **Kiến trúc & Hợp đồng** | Kiến trúc phân tầng C4 Container, ranh giới 8 module (`MOD-xxx`), mô hình ERD CSDL SQLite, bản đồ bộ nhớ Modbus TCP (`CTR-001`), API JSON và 5 quyết định kiến trúc (`ADR-xxx`). | [05-architecture/](05-architecture/)<br>• [Kiến trúc tổng thể](05-architecture/system.md)<br>• [Phân rã module & Trách nhiệm](05-architecture/modules.md)<br>• [Mô hình dữ liệu SQLite ERD](05-architecture/data-model.md)<br>• [Hợp đồng Modbus & API](05-architecture/contracts.md)<br>• [Quyết định kỹ thuật ADR](05-architecture/decisions.md) |
| **06** | **Kế hoạch kiểm chứng** | Chiến lược đo kiểm đa tầng (HIL, Benchmark quang học, Tiêm lỗi), 14 ca thử nghiệm thu chi tiết (`TC-xxx`) và tiêu chí hoàn thành nghiệm thu (DoD). | [06-verification/](06-verification/)<br>• [Chiến lược kiểm chứng](06-verification/test-strategy.md)<br>• [Ca thử nghiệm thu chi tiết](06-verification/acceptance-tests.md)<br>• [Tiêu chí hoàn thành DoD](06-verification/definition-of-done.md) |
| **07** | **Bảng truy vết** | Ma trận truy vết hai chiều khép kín 100% giữa Mục tiêu $\leftrightarrow$ Yêu cầu $\leftrightarrow$ Module $\leftrightarrow$ Kiểm thử $\leftrightarrow$ Gói việc; báo cáo phân tích khoảng trống và tình trạng 6 vấn đề mở. | [07-traceability/](07-traceability/)<br>• [Ma trận truy vết 2 chiều](07-traceability/matrix.md)<br>• [Phân tích khoảng trống](07-traceability/gap-analysis.md) |
| **08** | **Kế hoạch triển khai & Phiếu giao việc** | Lộ trình cột mốc (Milestones M0-M5), đồ thị phụ thuộc DAG đường găng, 7 phiếu giao việc (`TASK-xxx`) có whitelist file cụ thể và bảng sẵn sàng lập trình. | [08-delivery/](08-delivery/)<br>• [Lộ trình & Phụ thuộc DAG](08-delivery/plan.md)<br>• [Phiếu giao việc Task Packages](08-delivery/task-packages.md)<br>• [Sẵn sàng lập trình](08-delivery/readiness.md) |

---

## Phân công Trách nhiệm Nhóm Kỹ thuật (5 Thành viên)

* **Tùng — Cơ điện & Điều khiển:** Chủ trì thiết kế cơ khí, FSM Servo Panasonic A5, phanh từ giữ tải, cửa vít me, khóa liên động an toàn và mạch E-STOP (`TASK-004`, `TASK-005`, `TASK-006`).
* **Vũ — Phần mềm & Dữ liệu:** Chủ trì kiến trúc máy tính nhúng Raspberry Pi, CSDL SQLite, giao thức Modbus TCP, pipeline thị giác kiểm đếm lòng khay Poka-Yoke và xử lý ngoại lệ Phương án A (`TASK-001`, `TASK-002`, `TASK-007`).
* **Nghị — Thị giác & Sinh trắc học:** Chủ trì pipeline nhận diện khuôn mặt công nhân qua Camera 1, thuật toán trích xuất vector đặc trưng và quy trình đăng ký người dùng mới (`TASK-003`).
* **Hải — Chuẩn hóa Sơ đồ & Trình bày:** Chủ trì rà soát chất lượng sơ đồ, đảm bảo cú pháp UML/BPMN chuẩn xác, loại trừ 6 lỗi thiết kế kinh điển (trộn cấp độ, mờ điều kiện, giao cắt dây nối, thiếu chủ thể, thiếu luồng lỗi, lẫn hành động/điều kiện).
* **Hiền — Đo kiểm & Quản trị Chất lượng:** Chủ trì xây dựng kịch bản 14 ca thử nghiệm thu (`TC-xxx`), quản lý ma trận truy vết hai chiều và theo dõi tiến độ giải quyết 6 vấn đề kỹ thuật mở.

---

> [!IMPORTANT]
> **Quản lý các điểm kỹ thuật chưa chốt:**  
> Hệ thống hiện có 6 vấn đề kỹ thuật thực nghiệm đang trong quá trình thu thập bằng chứng đo kiểm (C-01 đến C-06). Chi tiết câu hỏi, phương án và phân tích ảnh hưởng được theo dõi độc lập tại file [`docs-clarifications.md`](../docs-clarifications.md) nằm ngang hàng với thư mục `docs/`.
