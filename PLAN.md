# ChatHRMS Testing Plan

Bản kế hoạch này được lập bởi **planer** agent nhằm đảm bảo toàn bộ hệ thống ChatHRMS hoạt động ổn định, chính xác và bảo mật. Kế hoạch được phân bổ cho các agent thực thi.

## 1. Mục tiêu kiểm thử
- Xác minh tính chính xác của các sub-agents logic (backend).
- Đảm bảo giao diện người dùng (UI) hoạt động mượt mà và phản hồi đúng (frontend).
- Kiểm tra luồng tích hợp từ lúc user nhập liệu đến khi kết quả được trả về.
- Kiểm tra khả năng xử lý tài liệu (RAG).

---

## 2. Danh sách nhiệm vụ (Tasks)

### Phân công cho: tester
**Nhiệm vụ 1: Backend Unit & Integration Tests**
- **Mục tiêu:** Kiểm tra các API endpoint và logic nghiệp vụ.
- **Chi tiết:**
  - Viết test case cho `search_hr_policy` (RAG service) với các tài liệu hiện có trong thư mục `publics/`.
  - Kiểm tra logic của `leave_insights` (phân tích nghỉ phép) với các dữ liệu biên.
  - Kiểm tra `ticket_analytics` với các loại biểu đồ khác nhau (pie, bar, line).
  - Đảm bảo phân quyền (Role-based Access Control) hoạt động đúng: User không thể xem dữ liệu của người khác trừ khi là Admin.
- **Đầu ra:** Báo cáo pytest đạt 100% pass cho các module mới.

**Nhiệm vụ 2: Automated E2E Testing**
- **Mục tiêu:** Kiểm tra toàn bộ luồng người dùng.
- **Chi tiết:**
  - Giả lập luồng: Đăng nhập -> Hỏi về chính sách -> Xin nghỉ phép -> Kiểm tra ticket vừa tạo trong panel "My Tickets".
  - Giả lập luồng Admin: Đăng nhập -> Xem biểu đồ thống kê -> Phê duyệt ticket.
- **Đầu ra:** Scripts kiểm thử tự động (Playwright hoặc Cypress).

---

### Phân công cho: frontend
**Nhiệm vụ 3: UI/UX & API Integration Testing**
- **Mục tiêu:** Kiểm tra khả năng hiển thị và tương tác của giao diện.
- **Chi tiết:**
  - Kiểm tra hiển thị các loại biểu đồ (PieChart, BarChart) từ API backend.
  - Kiểm tra validation của các Form (TicketForm) trước khi gửi.
  - Đảm bảo Typing Indicator và trạng thái Loading hoạt động đồng bộ với API.
  - Kiểm tra responsive trên các kích thước màn hình khác nhau (Mobile, Tablet, Desktop).
- **Đầu ra:** Checklist kiểm thử giao diện và sửa lỗi UI phát sinh.

---

### Phân công cho: backend-ai
**Nhiệm vụ 4: Data Integrity & Error Handling**
- **Mục tiêu:** Đảm bảo hệ thống bền bỉ trước các đầu vào không hợp lệ.
- **Chi tiết:**
  - Cải thiện thông báo lỗi khi LLM không thể gọi tool hoặc tool trả về lỗi.
  - Kiểm tra việc xử lý file attachment (docx, pdf) khi user gửi lên.
  - Đảm bảo database (SQLite) và Vector DB (ChromaDB) được đồng bộ chính xác khi có tài liệu mới được upload.
- **Đầu ra:** Mã lỗi và log được chuẩn hóa, hệ thống không bị crash khi input sai format.

---

## 3. Thứ tự thực hiện
1. **tester**: Thực hiện Nhiệm vụ 1 (Backend Tests) để đảm bảo core logic ổn định.
2. **frontend**: Thực hiện Nhiệm vụ 3 (UI Integration) song song với việc backend sửa lỗi.
3. **backend-ai**: Thực hiện Nhiệm vụ 4 (Error Handling).
4. **tester**: Thực hiện Nhiệm vụ 2 (E2E Tests) để nghiệm thu cuối cùng.

---

## 4. Hướng dẫn thực thi
Bạn hãy gọi các agent theo thứ tự sau:
1. Gọi `tester` để bắt đầu viết thêm các test case chuyên sâu cho Backend.
2. Gọi `frontend` để kiểm tra giao diện và tích hợp.
3. Cuối cùng, gọi `tester` một lần nữa để chạy E2E tests.
