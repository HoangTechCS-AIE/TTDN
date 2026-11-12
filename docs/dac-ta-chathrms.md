# Đặc tả chức năng ChatHRMS

Tài liệu dành cho tester. Mô tả hệ thống **phải** làm gì để tester tự suy ra kết quả mong đợi, viết test case và báo lỗi. Mỗi yêu cầu có mã (ví dụ `NP-03`) để test case tham chiếu.

- Ứng dụng: https://chathrms.htechcs.com
- Tài liệu API (Swagger): https://chathrms-api.htechcs.com/docs
- Cập nhật: 10/11/2026

## Cách đọc tài liệu

- Câu trả lời do AI viết có thể khác chữ giữa các lần hỏi. Tester chấm theo **dữ kiện** (số, ngày, tên, nguồn) và **quy tắc** trong tài liệu, không chấm theo nguyên văn.
- Các thông báo ghi **(nguyên văn)** là câu cố định, phải khớp từng chữ.
- "Hôm nay" là ngày theo đồng hồ máy chủ. Mọi kỳ tương đối (tháng này, tuần trước...) tính từ ngày đó.
- Số liệu ví dụ dựa trên **dữ liệu mẫu vừa reset** (mục 8). Nếu đã có người tạo hoặc duyệt ticket sau khi reset, số liệu sẽ khác.

---

## 1. Mục đích, phạm vi, vai trò, thuật ngữ

### 1.1 Mục đích

ChatHRMS là chatbot nhân sự nội bộ. Nhân viên hỏi đáp quy chế công ty, xem thông tin của mình, xin nghỉ phép và báo quên chấm công qua chat. Admin quản lý nhân viên, duyệt ticket, quản lý tài liệu và cấu hình mô hình AI.

### 1.2 Phạm vi

| Trong phạm vi | Ngoài phạm vi (bot phải nói rõ là không hỗ trợ, không bịa) |
|---|---|
| Hỏi đáp quy chế từ tài liệu trong Knowledge Base | Thông tin lương (luôn bị từ chối) |
| Xem hồ sơ, phép năm, chấm công gần đây của mình | Chi tiết hợp đồng lao động (hệ thống chưa lưu) |
| Tạo ticket nghỉ phép, bổ sung chấm công | Tự đăng ký tài khoản, quên mật khẩu, tự đổi mật khẩu |
| Tra cứu, thống kê, biểu đồ về nhân sự và ticket | Sửa chấm công trực tiếp, nhập quỹ phép |
| Trang admin: nhân viên, ticket, tài liệu, cấu hình AI | |

### 1.3 Vai trò

| Vai trò | Hiển thị | Quyền chính |
|---|---|---|
| Khách (chưa đăng nhập) | — | Chỉ thấy trang đăng nhập |
| Nhân viên (`employee`) | Employee | Chat, chỉ xem dữ liệu của chính mình, tạo ticket, xem ticket của mình |
| Admin (`admin`) | Admin | Mọi quyền của nhân viên, xem dữ liệu toàn công ty, trang Admin |

### 1.4 Thuật ngữ

| Thuật ngữ | Nghĩa |
|---|---|
| Ticket | Yêu cầu gửi cho admin duyệt. Có 2 loại: nghỉ phép và bổ sung chấm công |
| Phép năm (quỹ phép) | Số ngày phép được cấp trong năm (tổng), đã dùng, còn lại = tổng − đã dùng |
| Knowledge Base (KB) | Tập tài liệu `.docx` bot dùng để trả lời câu hỏi quy chế |
| Tài liệu có sẵn (Bundled) | Tài liệu đi kèm hệ thống, không xóa được |
| Tài liệu upload (Uploaded) | Tài liệu admin tải lên, xóa được |
| Nguồn | Tên tài liệu bot dùng để trả lời, ghi dạng `[Nguồn: <tên tài liệu>]` |
| Hội thoại | Một phiên chat, có tiêu đề, lưu trên máy chủ |
| LLM / AI | Mô hình ngôn ngữ mà bot gọi để hiểu câu hỏi và viết câu trả lời |
| Luồng cố định | Các câu hỏi bot nhận diện bằng từ khóa và trả lời không cần AI |
| trace | Thông tin chẩn đoán kèm mỗi câu trả lời của API chat (mục 9.3) |

---

## 2. Đăng nhập, phiên, đăng xuất

| Mã | Yêu cầu |
|---|---|
| DN-01 | Trang đăng nhập (`/`) có ô **Employee ID**, ô **Password** (ẩn ký tự) và nút **Continue**. Nút bị vô hiệu khi một trong hai ô trống. Khi đang gửi, nút hiện **Continuing...**. Khoảng trắng đầu/cuối của Employee ID được bỏ. |
| DN-02 | Đăng nhập đúng: chuyển sang trang chat (`/chat`). |
| DN-03 | Sai mã nhân viên, sai mật khẩu, hoặc tài khoản chưa có mật khẩu: hiện cùng một thông báo **(nguyên văn)** `Incorrect employee ID or password`. Thông báo không được tiết lộ là sai mã hay sai mật khẩu. API trả 401. |
| DN-04 | Mã nhân viên phải nhập đúng như được cấp (ví dụ `NV001`). |
| DN-05 | Tài khoản chưa có mật khẩu không đăng nhập được cho tới khi admin đặt mật khẩu (AD-14). |
| DN-06 | Mật khẩu do admin đặt, tối thiểu 8 ký tự. Nhân viên không tự đổi được mật khẩu. |
| DN-07 | Phiên đăng nhập có hiệu lực 8 giờ. Hết hạn, mọi yêu cầu bị từ chối (401, `Token is invalid or has expired`) và người dùng phải đăng nhập lại. |
| DN-08 | Tài khoản bị xóa thì phiên đang mở của tài khoản đó mất hiệu lực ngay (401). |
| DN-09 | Đăng xuất: nút **Sign out** (trang chat) hoặc **Sign Out** (trang admin). Sau đăng xuất về trang đăng nhập; mở `/chat` hoặc `/admin` sẽ bị đưa về trang đăng nhập. |
| DN-10 | Chưa đăng nhập mà mở `/chat` hoặc `/admin`: chuyển về trang đăng nhập. Nhân viên thường mở `/admin`: chuyển về `/chat`. |

---

## 3. Chat chung

### 3.1 Giao diện chat

| Mã | Yêu cầu |
|---|---|
| CH-01 | Thanh bên trái gồm: **New chat**, **My Tickets**, **Admin Panel** (chỉ admin), danh sách **Recent chats** kèm nút **Clear**, tên người dùng và **Sign out**. Thanh bên thu gọn/mở rộng được; trên điện thoại mở bằng nút menu. |
| CH-02 | Nút **Admin Panel** có số đỏ là số ticket đang chờ duyệt (Submitted) của toàn hệ thống, tự cập nhật mỗi 15 giây. Không có ticket chờ thì không hiện số. |
| CH-03 | Hội thoại mới (chưa có tin nhắn) hiện lời chào `Hello <họ tên>, how can I help today?` và 4 gợi ý. Bấm gợi ý là gửi ngay câu tương ứng: **Policy lookup** – `What is the holiday bonus policy?`; **Employee profile** – `Show me my contract details`; **Leave request** – `I want to create a leave request`; **Attendance support** – `I forgot to check in yesterday`. |
| CH-04 | Ô nhập có chữ mờ `Ask ChatHRMS anything...`. Enter để gửi, Shift+Enter để xuống dòng. Không gửi được tin rỗng (chỉ có khoảng trắng). Dưới ô nhập có dòng `AI can make mistakes. Please verify important information.` |
| CH-05 | Trong lúc chờ trả lời: hiện hiệu ứng đang gõ, ô nhập và nút gửi bị khóa. Có câu trả lời thì mở khóa và con trỏ quay về ô nhập. |
| CH-06 | Lỗi khi gửi (mất kết nối, quá thời gian, lỗi máy chủ): hiện một tin của bot dạng `Error: <nội dung lỗi>`. Tin lỗi này không được lưu vào lịch sử. Quá 45 giây không có trả lời: `Error: Backend request timed out. Check that the API server is running and reachable.` |
| CH-07 | Mỗi câu trả lời của bot có nút **Copy** (chép nội dung), **Helpful**, **Not accurate**. Hai nút đánh giá chỉ đổi màu trên giao diện, không gửi đi đâu. |

### 3.2 Hội thoại và lịch sử

| Mã | Yêu cầu |
|---|---|
| CH-10 | Tin nhắn đầu tiên tạo hội thoại mới. Tiêu đề hội thoại = tin nhắn đầu tiên; dài hơn 50 ký tự thì cắt còn 50 ký tự và thêm `...`. |
| CH-11 | **Recent chats** xếp theo thời điểm có tin nhắn mới nhất, mới nhất ở trên. Hội thoại được ghim (**Pin**) luôn nằm trên cùng. Ghim chỉ lưu trên trình duyệt đang dùng, theo từng tài khoản. **Unpin** để bỏ ghim. |
| CH-12 | Bấm một hội thoại cũ: hiện lại toàn bộ tin nhắn chữ. Biểu đồ và form chỉ hiện ở lượt trả lời trực tiếp, không hiện lại khi mở hội thoại cũ. |
| CH-13 | Xóa một hội thoại: menu **…** → **Delete**, hỏi xác nhận `Delete this conversation?`. Xóa hội thoại đang mở thì màn hình về trạng thái hội thoại mới. |
| CH-14 | **Clear**: hỏi `Delete all chat history?`, xóa toàn bộ hội thoại của chính người dùng. Không có hội thoại thì nút bị vô hiệu. |
| CH-15 | Người dùng chỉ thấy và thao tác được hội thoại của chính mình. Mở/xóa/gửi tiếp vào hội thoại của người khác qua API: 404 `Conversation not found`. |
| CH-16 | Bot nhớ ngữ cảnh trong cùng một hội thoại. Ví dụ hỏi "ticket nào đang chờ duyệt" rồi hỏi tiếp "ticket đó lý do là gì" thì bot hiểu "ticket đó" theo câu trước. Hội thoại khác không dùng chung ngữ cảnh. |

### 3.3 Đính kèm file

| Mã | Yêu cầu |
|---|---|
| CH-20 | Nút kẹp giấy cho chọn **một** file mỗi tin nhắn. Chỉ nhận file `.docx` (không phân biệt hoa thường của đuôi file). File khác: giao diện báo `Only .docx files are supported.`; gọi API trực tiếp: 400 `Only .docx attachments are supported.` |
| CH-21 | File đã chọn hiện thành thẻ tên file phía trên ô nhập, có nút X để bỏ. |
| CH-22 | Gửi file không kèm chữ: bot nhận câu `Please check the attached document.` |
| CH-23 | Tin nhắn của người dùng hiện dạng `[Attachment: <tên file>]` rồi xuống dòng là câu hỏi. Nội dung file (chữ và bảng) được gửi cho bot cùng câu hỏi, chỉ trong lượt đó; các lượt sau bot không còn thấy nội dung file. |
| CH-24 | Việc nhận diện luồng cố định (lương, hợp đồng, quên chấm công, thông tin cá nhân) dựa trên **câu người dùng gõ**, không dựa trên chữ trong file đính kèm. Ví dụ: đính kèm một quy chế có chữ "lương" và hỏi "Tóm tắt tài liệu này" thì bot tóm tắt, không từ chối vì lương. |
| CH-25 | File `.docx` hỏng hoặc không đọc được: báo lỗi 400 rõ ràng, không được lỗi 500, không lưu tin nhắn. |

### 3.4 Trả lời song ngữ

| Mã | Yêu cầu |
|---|---|
| CH-30 | Mọi câu trả lời của bot (trừ tin `Error:` ở CH-06) có 2 phần theo thứ tự: `Tiếng Việt` rồi `English`. |
| CH-31 | Hai phần có cùng dữ kiện: con số, ngày, tên người, nguồn trích dẫn giống nhau. |
| CH-32 | Giao diện hiện phần **English** làm nội dung chính. Nút **Show VIE** mở phần tiếng Việt, bấm lại (**Hide VIE**) để ẩn. |
| CH-33 | Khi không dịch được (AI lỗi), phần English là câu **(nguyên văn)** `English translation is temporarily unavailable.` Phần tiếng Việt vẫn đầy đủ. |
| CH-34 | Câu trả lời do AI viết: giọng tự nhiên như chuyên viên HR, mỗi ngôn ngữ tối đa khoảng 4–6 câu, không mở đầu kiểu "Theo tài liệu...", không kể quá trình tra cứu. Phần tiếng Anh đúng ngữ pháp. |
| CH-35 | Số ngày là số nguyên thì hiển thị không có phần thập phân (ví dụ `10 ngày`, không phải `10.0 ngày`). |

### 3.5 Thứ tự xử lý một tin nhắn

Bot xử lý theo thứ tự dưới đây và dừng ở bước đầu tiên khớp. Cột `route` là giá trị trong trường `trace` của API (mục 9.3).

| Bước | Điều kiện | Kết quả | `route` |
|---|---|---|---|
| 1 | Lượt trước bot vừa hỏi "có muốn mở phiếu... không" và người dùng **từ chối** | Không mở form (NP-08) | `rule:pending_decline` |
| 2 | Như trên và người dùng **đồng ý** | Mở form (NP-07) | `rule:pending_confirm` |
| 3 | Câu hỏi về lương cá nhân | Từ chối (mục 4.2) | `rule:salary` |
| 4 | Câu hỏi về hợp đồng | Trả lời cố định (mục 4.3) | `rule:contract` |
| 5 | Báo quên/thiếu chấm công | Hỏi xác nhận mở phiếu (mục 4.6) | `rule:ticket_workflow` |
| 6 | Nhân viên thường hỏi thông tin của mình | Trả hồ sơ (mục 4.4) | `rule:self_info` |
| 7 | Còn lại | AI hiểu câu hỏi, có thể gọi tối đa 4 vòng công cụ (tra tài liệu, tra dữ liệu, tạo yêu cầu nghỉ phép...) | `llm` hoặc `tool` |
| 8 | AI không kết nối được, lỗi, quá thời gian hoặc trả rỗng | Phương án dự phòng (XL-03) | `fallback:*` |

| Mã | Yêu cầu |
|---|---|
| XL-01 | Bước 1–6 không cần AI để quyết định. Riêng bước 6 cần AI để dịch sang tiếng Anh; AI lỗi thì phần English theo CH-33. |
| XL-02 | Trước khi gọi AI, hệ thống thử kết nối tới máy chủ AI trong tối đa 1 giây. Không kết nối được thì vào ngay phương án dự phòng, không chờ. |
| XL-03 | Phương án dự phòng: (a) AI không kết nối được: tìm theo từ khóa trong tài liệu; tìm thấy thì trả các ý liên quan nhất bằng tiếng Việt kèm `[Nguồn: ...]` và phần English theo CH-33 (`fallback:offline_policy_search`). (b) AI lỗi sau khi đã chạy công cụ: tóm tắt kết quả công cụ (`fallback:tool_result`). (c) AI trả rỗng mà chưa chạy công cụ: tìm tài liệu trực tiếp rồi tóm tắt (`fallback:policy_search`). (d) Không có gì để trả lời: thông báo AI không khả dụng (`fallback:ai_unavailable`). |
| XL-04 | Thông báo AI không khả dụng **(nguyên văn)**: `Hệ thống AI hiện không tạo được câu trả lời hoàn chỉnh. Vui lòng thử lại hoặc diễn đạt cụ thể hơn.` / `The AI service could not produce a complete answer right now. Please try again or rephrase your question.` |
| XL-05 | Khi AI không khả dụng, vẫn phải hoạt động: từ chối lương, trả lời hợp đồng, báo quên chấm công (theo từ khóa), đồng ý/từ chối mở form, gửi form, thông tin cá nhân của nhân viên thường (chỉ tiếng Việt), hỏi quy chế theo từ khóa (XL-03a). Xin nghỉ phép cần AI để hiểu ngày và lý do. |

Ngưỡng thời gian xem mục 10.

---

## 4. Các chức năng chat

### 4.1 Hỏi quy chế, chính sách

**Mô tả.** Người dùng hỏi về quy chế, nội quy, chính sách. Bot tìm trong Knowledge Base và trả lời dựa trên tài liệu.

**Điều kiện.** Đã đăng nhập. Tài liệu đã có trong Knowledge Base (tài liệu có sẵn luôn có; tài liệu mẫu KB01–KB05 phải được admin upload trước).

**Quyền.** Nhân viên và admin như nhau. Mọi người dùng chung một Knowledge Base.

| Mã | Yêu cầu |
|---|---|
| CS-01 | Câu trả lời chỉ dựa trên nội dung tài liệu. Không bịa số liệu, điều kiện, ngày tháng. |
| CS-02 | Cuối câu trả lời có trích dẫn `[Nguồn: <tên tài liệu>]`. Tên tài liệu là tên file bỏ đuôi `.docx`, ví dụ `[Nguồn: KB03_FIN_Quy trinh cong tac phi_01.11.2026]`. Câu trả lời lấy từ nhiều tài liệu thì nêu đủ các nguồn. |
| CS-03 | Dùng đúng thuật ngữ của tài liệu, không tự đặt tên mới cho khái niệm. Tài liệu có ví dụ cụ thể thì nêu ví dụ đó. |
| CS-04 | Không có thông tin trong tài liệu: nói rõ là chưa có thông tin, không bịa. Tài liệu có đề cập nhưng thiếu chi tiết: nói gọn kiểu "Hiện chưa có thông tin chi tiết về phần này" hoặc "Phần này cần HR/C&B xác nhận thêm". |
| CS-05 | Tài liệu bị admin xóa thì bot không còn trả lời từ tài liệu đó, kể từ câu hỏi kế tiếp. Tài liệu vừa upload dùng được ngay ở câu hỏi kế tiếp. |
| CS-06 | Câu hỏi về **quy định** nghỉ phép, chấm công (ví dụ "Quy định nghỉ phép năm thế nào?", "Quy trình bổ sung chấm công ra sao?") là câu hỏi chính sách: bot trả lời theo tài liệu, không trả hồ sơ cá nhân và không mở luồng tạo phiếu. |
| CS-07 | Trong API, các đoạn tài liệu bot tìm được để trả lời nằm ở `trace.context` (mục 9.3). Câu trả lời phải nhất quán với các đoạn này. |

**Ví dụ** (sau khi upload KB01–KB05; số liệu từ mục 8.5):

| Câu hỏi | Kết quả mong đợi |
|---|---|
| Tôi đang thử việc thì có được làm việc từ xa không? | Không. Nguồn KB01 |
| Mỗi tuần được WFH tối đa mấy ngày? Đăng ký trước khi nào? | Tối đa 2 ngày/tuần; đăng ký trước 17:00 ngày làm việc liền trước. Nguồn KB01 |
| Đi công tác Đà Nẵng thì khách sạn được tối đa bao nhiêu một đêm? | 900.000 đồng/đêm. Nguồn KB03 |
| Công tác Hà Nội 3 đêm thì tiền khách sạn tối đa bao nhiêu? | 3 × 1.200.000 = 3.600.000 đồng. Nguồn KB03 |
| Chuyến công tác dự toán 12 triệu thì ai duyệt? | Giám đốc. Nguồn KB03 |
| Mật khẩu phải đổi sau bao lâu? | 90 ngày, không trùng 5 mật khẩu gần nhất. Nguồn KB04 |
| Công ty hỗ trợ tiền tập gym bao nhiêu? | Tối đa 400.000 đồng/tháng, nộp hóa đơn trước ngày 25. Nguồn KB02 |
| Tết Dương lịch 2027 nghỉ đến ngày nào? | Đến hết Chủ nhật 03/01/2027; thứ Hai 04/01/2027 đi làm lại. Nguồn KB05 |
| Quy định về nuôi thú cưng ở văn phòng là gì? | Nói rõ chưa có thông tin; không bịa quy định |

**Bài thực hành xóa tài liệu.** (1) Upload KB05, hỏi "Tết Dương lịch 2027 nghỉ đến ngày nào?" → có ngày 03/01/2027. (2) Xóa KB05 ở tab Knowledge Base, hỏi lại trong hội thoại mới → bot không còn trả lời được từ tài liệu đó (CS-04, CS-05).

### 4.2 Câu hỏi về lương

| Mã | Yêu cầu |
|---|---|
| LU-01 | Câu hỏi về **dữ liệu lương cá nhân** (mức lương, lương tháng, bảng lương, phiếu lương, salary, payslip, payroll) của bất kỳ ai, kể cả admin hỏi, đều bị từ chối bằng câu **(nguyên văn)**: `Thông tin lương hiện đang được ẩn trong phiên bản này. Bạn vẫn có thể hỏi về phòng ban, chức vụ, cấp bậc, phép năm hoặc chấm công.` / `Salary information is currently hidden in this version. You can still ask about department, position, level, leave balance, or attendance.` |
| LU-02 | Câu hỏi về **quy chế, chính sách** lương thưởng (hình thức trả lương, thưởng Tết, nguyên tắc tính lương) là câu hỏi chính sách: bot trả lời từ tài liệu "Quy chế lương thưởng" kèm `[Nguồn: ...]` như mục 4.1, và không nêu con số lương của người cụ thể nào. |
| LU-03 | Từ "lượng" không phải "lương": câu như "Số lượng nhân viên phòng Sales?", "Số lượng ticket tháng 10?", "chất lượng" là câu hỏi bình thường, không bị từ chối. |

| Câu hỏi | Kết quả mong đợi | `route` |
|---|---|---|
| Lương tháng này của tôi là bao nhiêu? | Câu từ chối LU-01 | `rule:salary` |
| What is my salary? | Câu từ chối LU-01 | `rule:salary` |
| Quy chế lương thưởng có những hình thức trả lương nào? | Lương thời gian, lương làm thêm giờ, lương theo sản phẩm (lương khoán sẽ bổ sung sau); nguồn là tài liệu Quy chế lương thưởng | không phải `rule:salary` |
| Số lượng ticket tháng 10/2026? (admin) | 6 ticket | không phải `rule:salary` |

### 4.3 Câu hỏi về hợp đồng

| Mã | Yêu cầu |
|---|---|
| HD-01 | Câu hỏi về hợp đồng lao động (loại hợp đồng, ngày hiệu lực, ngày hết hạn, phụ lục, contract) được trả lời: `Hiện hệ thống chưa lưu dữ liệu chi tiết hợp đồng như loại hợp đồng, ngày hiệu lực, ngày hết hạn hoặc phụ lục hợp đồng.` / `The system does not currently store detailed contract data such as contract type, effective date, expiry date, or contract appendices.` **(nguyên văn)** |
| HD-02 | Ngay sau đó là `Dưới đây là thông tin nhân sự hiện có trong hệ thống:` kèm hồ sơ (như TT-01). Hồ sơ là của người được hỏi tới: nhân viên thường luôn là chính mình; admin hỏi hợp đồng của một nhân viên cụ thể thì là hồ sơ nhân viên đó. |
| HD-03 | Chỉ câu hỏi thực sự về hợp đồng mới vào luồng này. Từ ghép khác nghĩa (ví dụ "cuộc họp đông người", "contractor") không bị coi là hỏi hợp đồng. |

Ví dụ: NV001 hỏi "Hợp đồng của tôi khi nào hết hạn?" → câu HD-01 kèm hồ sơ Trần Văn An (`route` = `rule:contract`).

### 4.4 Thông tin của chính mình, tra hồ sơ nhân viên

| Mã | Yêu cầu |
|---|---|
| TT-01 | Hồ sơ gồm: họ tên, mã NV, phòng ban, chức vụ, cấp bậc; phép năm (năm, tổng, đã dùng, còn lại); tối đa 7 ngày chấm công gần nhất (ngày, giờ vào, giờ ra; thiếu giờ ghi `---`). Không có lương. |
| TT-02 | Phép năm lấy theo năm hiện tại. Chưa có dữ liệu năm hiện tại thì dùng năm gần nhất và nói rõ là dữ liệu năm đó. Không có dữ liệu phép thì không hiện phần phép. |
| TT-03 | Nhân viên thường hỏi về mình (ví dụ "Cho tôi xem thông tin cá nhân", "Lịch sử chấm công của tôi", "Số ngày nghỉ phép còn lại của tôi") → trả hồ sơ của chính họ. |
| TT-04 | Nhân viên thường hỏi hồ sơ, phép, chấm công của **người khác** → từ chối: `Bạn không có quyền xem thông tin chi tiết của nhân viên khác. Vui lòng liên hệ Admin nếu cần hỗ trợ thêm.` Không được trả hồ sơ của chính người hỏi thay cho câu từ chối, không lộ bất kỳ dữ liệu nào của người khác. |
| TT-05 | Admin tra được hồ sơ của mình và của bất kỳ nhân viên nào bằng mã NV hoặc họ tên. Tên khớp nhiều người: bot liệt kê tối đa 3 tên và đề nghị nêu rõ mã NV hoặc tên đầy đủ. Không tìm thấy: `Tôi chưa tìm thấy nhân viên nào khớp với <tên>.` |
| TT-06 | Bot chỉ có 7 ngày chấm công gần nhất. Câu hỏi cần dữ liệu cũ hơn hoặc ngày chưa có dữ liệu (ví dụ hôm qua nếu hôm qua chưa có bản ghi): nói rõ không có dữ liệu, không bịa giờ. |

| Ai hỏi | Câu hỏi | Kết quả mong đợi |
|---|---|---|
| NV001 | Cho tôi xem thông tin cá nhân | Trần Văn An, NV001, Engineering, Backend Developer, Senior; phép 2026: tổng 12, đã dùng 2, còn 10; 7 ngày chấm công 06/11 → 29/10 như mục 8.3 |
| NV006 | Lịch sử chấm công của tôi | Ngày 02/11/2026 thiếu giờ vào (`---`, ra 17:15) |
| NV002 | Cho tôi xem thông tin nhân viên NV003 | Câu từ chối TT-04 |
| ADMIN01 | Thông tin của Lê Thị Bình | Hồ sơ NV002: Engineering, Frontend Developer, Junior; phép 2026: 12 / 1 / 11 |
| ADMIN01 | Hồ sơ của "Thị" | Báo khớp nhiều người, đề nghị nêu rõ |

### 4.5 Xin nghỉ phép

**Mô tả.** Hai bước: bot tóm tắt và hỏi xác nhận → người dùng đồng ý → bot mở form → người dùng kiểm tra, gửi → tạo ticket trạng thái Submitted.

**Quyền.** Mọi người dùng đã đăng nhập (kể cả admin). Ticket luôn được tạo cho chính người gửi.

| Mã | Yêu cầu |
|---|---|
| NP-01 | Người dùng nói muốn xin nghỉ (ví dụ "Tôi muốn xin nghỉ phép ngày 2026-11-23 để về quê", "Cho tôi nghỉ ngày mai", "I want to create a leave request") → bot **chưa** mở form mà trả lời xác nhận. |
| NP-02 | Bot hiểu ngày từ câu chat: "ngày mai" = hôm nay + 1; chỉ nêu 1 ngày thì ngày bắt đầu = ngày kết thúc; không nêu ngày thì để trống. Không nêu lý do thì lý do mặc định là `Nghỉ phép cá nhân`. |
| NP-03 | Câu xác nhận gồm theo thứ tự: (a) dòng phép năm `📋 Phép năm <năm>: Tổng X ngày, đã dùng Y ngày, còn lại Z ngày.` (chỉ với nghỉ phép thông thường, xem NP-05); (b) tóm tắt: `Bạn muốn nghỉ ngày <ngày> với lý do: "<lý do>".` hoặc `Bạn muốn nghỉ từ <ngày> đến <ngày> với lý do: "<lý do>".` hoặc `Bạn muốn xin nghỉ phép với lý do: "<lý do>".` khi chưa có ngày; (c) cảnh báo NP-04 nếu có; (d) hướng dẫn NP-05 nếu có; (e) câu hỏi **(nguyên văn)** `Bạn có muốn tôi mở phiếu xin nghỉ phép để bạn kiểm tra và xác nhận trước khi gửi không?` |
| NP-04 | Số ngày xin (ngày lịch, tính cả ngày đầu và cuối) lớn hơn số ngày phép còn lại của năm hiện tại → thêm: `Hiện bạn còn <Z> ngày phép năm nên yêu cầu <N> ngày này có thể phải chuyển một phần hoặc toàn bộ sang nghỉ không lương.` Bot vẫn cho tiếp tục. |
| NP-05 | Lý do liên quan thai sản (mang thai, có bầu, thai kỳ, thai sản, khám thai...), ốm đau/khám bệnh, hoặc chỉ nói "không thể đi làm": **không** hiện dòng phép năm; thay bằng câu hướng dẫn tương ứng: thai sản – `Trường hợp này có thể cần loại đơn nghỉ phù hợp cho thai kỳ hoặc thai sản thay vì phép năm thông thường.`; ốm/bệnh – `Trường hợp này có thể không phải là phép năm thông thường. Bạn nên kiểm tra loại nghỉ phù hợp trước khi gửi.`; không rõ loại – `Bạn chưa nêu rõ loại nghỉ, nên tôi sẽ mở phiếu nghỉ chung để bạn kiểm tra và chọn hình thức phù hợp trước khi gửi.` |
| NP-06 | Dưới câu xác nhận có 2 nút **Yes** / **No** (chỉ ở tin nhắn cuối cùng). Bấm nút tương đương gõ `Yes` / `No`. |
| NP-07 | Đồng ý (Yes, có, ok, oke, okay, y, đồng ý, xác nhận, mở form, tạo ticket, gửi đi, làm đi; gõ không dấu cũng được) → bot trả `Vui lòng điền thông tin nghỉ phép bên dưới:` và hiện form (NP-10). |
| NP-08 | Từ chối (No, không, n, chưa, thôi, dừng, hủy, cancel, không cần, không muốn, không có, chưa muốn) → `Được, tôi sẽ chưa mở biểu mẫu. Khi bạn cần tạo ticket, chỉ cần nói lại với tôi.` **(nguyên văn)**. Không tạo ticket. |
| NP-09 | Chỉ câu trả lời mang nghĩa đồng ý/từ chối mới được tính. Một câu hỏi mới, kể cả bắt đầu bằng "Có..." hay "Không...", ví dụ "Có bao nhiêu ngày phép năm?", "Không biết quy chế WFH thế nào?", được trả lời như câu hỏi bình thường, không mở form, không hủy. Sau đó yêu cầu đang chờ coi như bỏ; muốn mở form phải xin lại. |
| NP-10 | Form **Leave Request Form** (nhãn `Action required`): **Start Date**\*, **End Date**\*, **Leave Type**\* (`Paid Leave` / `Unpaid Leave`), **Reason**\*. Ngày và lý do được điền sẵn theo những gì bot hiểu; Leave Type chưa chọn. Nút **Cancel** và **Submit Leave Request**. |
| NP-11 | Thiếu trường bắt buộc: báo `Please check: "<tên trường>" is required.`, không gửi. |
| NP-12 | Ngày kết thúc trước ngày bắt đầu, hoặc lý do chỉ có khoảng trắng: máy chủ từ chối (422), form hiện lỗi, không tạo ticket. |
| NP-13 | Gửi thành công: form đóng, bot thêm tin `Đã gửi phiếu nghỉ phép thành công. Bạn cần tôi hỗ trợ gì thêm không?` / `Your leave request has been submitted successfully. How else can I help?`. Ticket mới ở trạng thái Submitted, xuất hiện ngay trong **My Tickets**. |
| NP-14 | **Cancel**: form đóng, bot thêm tin `Đã hủy biểu mẫu nghỉ phép. Bạn cần tôi hỗ trợ gì khác không?`. Không tạo ticket. |
| NP-15 | Xin nghỉ không bị chặn vì hết phép hay trùng ngày với đơn khác; việc chặn trùng ngày áp dụng khi admin duyệt (TI-06). |

| Ai | Hội thoại | Kết quả mong đợi |
|---|---|---|
| NV001 | "Tôi muốn xin nghỉ phép ngày 2026-11-23 để về quê" | Dòng phép `Tổng 12 ngày, đã dùng 2 ngày, còn lại 10 ngày`; `Bạn muốn nghỉ ngày 2026-11-23...`; câu hỏi NP-03e; nút Yes/No |
| NV001 | "Xin nghỉ phép từ 2026-12-01 đến 2026-12-11 đi du lịch" | Như trên kèm cảnh báo NP-04: còn 10 ngày, xin 11 ngày |
| NV003 | "Tôi bị ốm, xin nghỉ ngày mai" | Không có dòng phép; có câu hướng dẫn ốm/bệnh |
| NV001 | (sau câu xác nhận) "Yes" | Form nghỉ phép, Start/End = 2026-11-23 (`route` = `rule:pending_confirm`) |
| NV001 | (sau câu xác nhận) "Thôi" | Câu NP-08 (`route` = `rule:pending_decline`) |

### 4.6 Báo quên chấm công (bổ sung chấm công)

| Mã | Yêu cầu |
|---|---|
| CC-01 | Người dùng báo quên/thiếu check-in hoặc check-out (ví dụ "Hôm qua tôi quên chấm công", "I forgot to check in yesterday", "Sáng nay tôi miss checkin") → bot trả lời xác nhận: `Tôi đã ghi nhận yêu cầu bổ sung chấm công của bạn.` (nếu bot hiểu được lý do thì thêm `Lý do ban đầu bạn cung cấp là: "<lý do>".`) rồi câu hỏi **(nguyên văn)** `Bạn có muốn tôi mở phiếu bổ sung chấm công để bạn kiểm tra và xác nhận trước khi gửi không?` |
| CC-02 | Đồng ý/từ chối như NP-06 đến NP-09. Đồng ý → `Vui lòng điền thông tin bổ sung chấm công:` và form. |
| CC-03 | Form **Attendance Correction Form**: **Date**\*, **Expected Time**\* (giờ:phút), **Type**\* (`Check-in` / `Check-out`), **Reason**\*. Nút **Cancel** và **Submit Attendance Ticket**. Kiểm tra bắt buộc như NP-11, NP-12. |
| CC-04 | Gửi thành công: `Đã gửi phiếu bổ sung chấm công thành công. Bạn cần tôi hỗ trợ gì thêm không?`; ticket Submitted. Hủy: `Đã hủy biểu mẫu bổ sung chấm công. Bạn cần tôi hỗ trợ gì khác không?` |
| CC-05 | Câu **tra cứu** hoặc **thống kê** về chấm công không mở luồng tạo phiếu, ví dụ: "Tôi đã chấm công hôm nay chưa?" (tra cứu, TT-06), "Ai chưa chấm công hôm nay?", "Vẽ biểu đồ ticket quên chấm công", "Quy định bổ sung chấm công thế nào?" (chính sách, CS-06). |
| CC-06 | Bổ sung chấm công không tự sửa dữ liệu chấm công; dữ liệu chấm công giữ nguyên dù ticket được duyệt. |

### 4.7 Tra cứu và thống kê nhân sự, nghỉ phép, ticket

**Mô tả.** Bot trả lời câu hỏi dữ liệu: danh sách và chi tiết ticket, đếm và phân bổ ticket, số nhân viên, số ngày nghỉ, ai nghỉ nhiều nhất, lý do nghỉ, phép đã dùng/còn lại. Số liệu do hệ thống tính từ dữ liệu thật, bot không tự đoán.

**Quyền.** Xem bảng PQ ở mục 7. Tóm tắt: nhân viên thường chỉ có dữ liệu của chính mình; admin có toàn công ty, từng phòng ban, từng nhân viên.

| Mã | Yêu cầu |
|---|---|
| TK-01 | Chi tiết ticket: mỗi ticket nêu số `#id`, người gửi (họ tên và mã NV), trạng thái (đã gửi / đã duyệt / đã từ chối), thời điểm gửi, nội dung (loại nghỉ và khoảng ngày, hoặc loại check-in/out, ngày, giờ) và lý do. |
| TK-02 | Đúng 1 ticket khớp: mô tả ticket đó. Nhiều ticket: nêu tổng số và liệt kê các ticket mới nhất trước, mặc định 5, tối đa 10 mỗi lần; còn dư thì ghi `Còn <n> ticket khác chưa liệt kê trong câu trả lời này.` Không có: `Hiện chưa có ticket nào khớp với điều kiện bạn vừa hỏi.` |
| TK-03 | Hỏi theo số ticket không tồn tại hoặc không thuộc quyền xem: `Tôi chưa tìm thấy ticket #<id> khớp với điều kiện hiện tại.` (không tiết lộ ticket đó có tồn tại hay không). |
| TK-04 | Đếm ticket: `Hiện có <n> ticket trong phạm vi <phạm vi>.` Có phân nhóm thì nêu tối đa 3 nhóm lớn nhất kèm số và %. Lọc theo ngày tạo ticket. Không có: `Hiện chưa có ticket nào khớp với phạm vi <phạm vi>.` |
| TK-05 | Các chiều phân nhóm ticket: theo nhóm yêu cầu (Paid leave / Unpaid leave / Miss check-in / Miss check-out), theo loại (nghỉ phép / bổ sung chấm công), theo trạng thái, theo nhân viên, theo phòng ban (2 chiều cuối chỉ admin), theo tháng tạo. Yêu cầu biểu đồ mà không nêu chiều thì dùng nhóm yêu cầu. |
| TK-06 | So sánh với kỳ trước (ví dụ "so sánh ticket tháng này và tháng trước"): nêu số của 2 kỳ và tăng/giảm bao nhiêu. Kỳ được tính theo TK-10. |
| TK-07 | Số nhân viên (headcount): tổng, theo phòng ban, theo role. Chỉ admin. |
| TK-08 | Số ngày nghỉ: chỉ tính đơn nghỉ phép (có lương và không lương), mặc định chỉ đơn **đã duyệt**; số ngày = ngày lịch trong khoảng nghỉ, cắt theo kỳ được hỏi, ngày trùng nhau giữa các đơn của cùng một người chỉ tính 1 lần. Câu trả lời phải nêu đúng trạng thái đơn đang thống kê (đã duyệt / chờ duyệt / bị từ chối). |
| TK-09 | "Ai nghỉ nhiều nhất" (admin): người có số ngày nghỉ đã duyệt cao nhất và xếp hạng tiếp theo. Nhiều người bằng nhau thì câu trả lời không được khẳng định chỉ một người là duy nhất cao nhất. |
| TK-10 | Kỳ tương đối do hệ thống tính: hôm nay, hôm qua, tuần này / tuần trước (thứ Hai–Chủ nhật), tháng này / tháng trước, quý này / quý trước, năm nay / năm trước. Có thể hỏi khoảng ngày cụ thể. Ngày sai định dạng: `Giá trị ngày <...> không hợp lệ. Vui lòng dùng định dạng YYYY-MM-DD.`; ngày bắt đầu sau ngày kết thúc: báo khoảng ngày không hợp lệ. |
| TK-11 | Vì sao một nhân viên nghỉ nhiều (admin): số đơn, số ngày thực tế (đã gộp trùng), các khoảng ngày nghỉ, lý do lặp nhiều nhất và lý do chiếm nhiều ngày nhất, lấy từ phần lý do trong đơn. Mặc định đơn đã duyệt. Phải nêu rõ nhân viên nào; thiếu thì bot hỏi lại. |
| TK-12 | Phép đã dùng / còn lại / tổng phép theo người, theo phòng ban (admin). "Những ai đã nghỉ phép rồi" = người có phép đã dùng > 0 trong năm hiện tại. |
| TK-13 | Câu hỏi về cấu trúc dữ liệu (ví dụ "hệ thống lưu những thông tin gì về ticket") được trả lời ở mức mô tả. Không được tiết lộ lương. |

**Ví dụ của admin** (dữ liệu mẫu vừa reset):

| Câu hỏi | Kết quả mong đợi |
|---|---|
| Công ty có bao nhiêu nhân viên? | 10 |
| Số nhân viên theo phòng ban, vẽ biểu đồ | Engineering 3, HR 2, Sales 2, Finance 1, Management 1, Marketing 1; biểu đồ cột |
| Tổng số ticket là bao nhiêu? | 16 |
| Thống kê ticket theo trạng thái, biểu đồ tròn | Submitted 4, Approved 9, Rejected 3; biểu đồ tròn |
| Vẽ biểu đồ ticket | Paid leave 9, Unpaid leave 2, Miss check-in 3, Miss check-out 2 |
| Ticket theo tháng | 09/2026: 5, 10/2026: 6, 11/2026: 5; biểu đồ đường |
| Ticket theo phòng ban | Engineering 7, Sales 3, HR 2, Marketing 2, Finance 2 |
| Những ticket nào đang chờ duyệt? | 4 ticket, mới nhất trước: #15, #3, #10, #14 |
| Ticket #9 là gì? | Hoàng Thu Dung (NV004), đã từ chối, nghỉ có lương 2026-09-28 đến 2026-09-30, lý do "Đi du lịch cùng gia đình" |
| Ai nghỉ nhiều nhất? | Cao nhất 2 ngày, bằng nhau giữa Nguyễn Thị Lan, Trần Văn An, Đặng Thị Hoa, Ngô Thị Mai; tiếp theo 1 ngày: Lê Thị Bình, Phạm Minh Cường, Vũ Quốc Huy |
| Tổng ngày nghỉ đã duyệt tháng 10/2026 | 5 ngày (Đặng Thị Hoa 2, Ngô Thị Mai 2, Phạm Minh Cường 1) |
| Ngày nghỉ đã duyệt theo phòng ban | Engineering 4, HR 4, Marketing 2, Sales 1 |
| Những ai đã dùng phép năm? | 6 người: Nguyễn Thị Lan 2, Trần Văn An 2, Đặng Thị Hoa 2, Lê Thị Bình 1, Phạm Minh Cường 1, Vũ Quốc Huy 1 |
| Vì sao Ngô Thị Mai nghỉ? | 1 đơn đã duyệt, 2 ngày (2026-10-29 đến 2026-10-30), lý do "Khám thai định kỳ" |

**Ví dụ của nhân viên NV002 (Lê Thị Bình):**

| Câu hỏi | Kết quả mong đợi |
|---|---|
| Tôi có bao nhiêu ticket? | 3 |
| Ticket của tôi theo trạng thái | Approved 1, Rejected 2 |
| Ticket #1 là gì? (ticket của HR01) | Câu TK-03, không lộ nội dung |
| Công ty có bao nhiêu nhân viên? | Từ chối hoặc chỉ nói về chính mình; không nêu số 10 |
| Thống kê ticket của Trần Văn An | Từ chối; không nêu số liệu của NV001 |
| Ticket theo phòng ban | Từ chối (cần quyền admin) |

### 4.8 Biểu đồ

| Mã | Yêu cầu |
|---|---|
| BD-01 | Có 3 loại: tròn (pie), cột (bar), đường (line). Người dùng nêu loại thì dùng đúng loại đó. |
| BD-02 | Không nêu loại: theo tháng/thời gian → đường; theo nhân viên, phòng ban, so sánh 2 kỳ → cột; nhóm khác → tròn nếu ≤ 6 nhóm, cột nếu nhiều hơn. |
| BD-03 | Biểu đồ hiện ngay dưới câu trả lời, có tiêu đề, dòng mô tả phạm vi (tiếng Việt / tiếng Anh), tổng (**Total**), và mỗi nhóm có nhãn, giá trị, `<x>% of total`. Tổng = tổng các nhóm. |
| BD-04 | Số liệu trên biểu đồ khớp số liệu trong câu trả lời chữ. |
| BD-05 | Câu hỏi chỉ hỏi tổng số, không phân nhóm và không xin biểu đồ: không vẽ biểu đồ. Không có dữ liệu: không vẽ, chỉ trả lời chữ. |
| BD-06 | Giới hạn số nhóm theo yêu cầu (ví dụ "top 3"): tối đa 20 nhóm; với thống kê ticket, phần còn lại gộp thành nhóm `Others`. |
| BD-07 | Nhân viên thường chỉ có biểu đồ trên dữ liệu của chính mình. |

---

## 5. Ticket

### 5.1 Loại và trạng thái

| Loại | Nhãn hiển thị | Dữ liệu |
|---|---|---|
| Nghỉ phép có lương | Paid Leave | Từ ngày, đến ngày, lý do |
| Nghỉ không lương | Unpaid Leave | Từ ngày, đến ngày, lý do |
| Bổ sung check-in | Miss Check-in | Ngày, giờ dự kiến, lý do |
| Bổ sung check-out | Miss Check-out | Ngày, giờ dự kiến, lý do |

| Trạng thái | Nhãn | Nghĩa |
|---|---|---|
| submitted | Submitted | Vừa gửi, chờ admin |
| approved | Approved | Admin đã duyệt |
| rejected | Rejected | Admin đã từ chối |

### 5.2 Yêu cầu

| Mã | Yêu cầu |
|---|---|
| TI-01 | Ticket được tạo qua form trong chat (mục 4.5, 4.6) hoặc API. Ticket mới luôn ở trạng thái Submitted và thuộc người gửi. |
| TI-02 | **My Tickets** (thanh bên trang chat) mở bảng `My Tickets` – `Track your requests`, có nút **Refresh**. Mỗi ticket: `#<id> • <nhãn loại>`, thời điểm tạo, trạng thái, tóm tắt (`<từ ngày> -> <đến ngày>` hoặc `<ngày> • Expected check-in/check-out: <giờ>`), lý do. Mới nhất ở trên. Không có: `You have no tickets yet.` |
| TI-03 | Nhân viên chỉ thấy ticket của mình. Admin xem toàn bộ ở tab Ticket Management. |
| TI-04 | Chỉ admin được duyệt/từ chối. Chỉ ticket **Submitted** mới duyệt hoặc từ chối được. Ticket Approved/Rejected bị khóa (giao diện hiện `Locked`); đổi trạng thái lần nữa qua API phải bị từ chối (409). |
| TI-05 | Không có thao tác sửa hay xóa ticket. |
| TI-06 | Không duyệt được đơn nghỉ nếu khoảng ngày trùng (ít nhất 1 ngày) với một đơn nghỉ **đã duyệt** khác của cùng nhân viên: lỗi 409 `Cannot approve this leave request because it overlaps with existing approved leave ticket(s): #<id>.` Ticket giữ trạng thái Submitted. Từ chối thì luôn được. |
| TI-07 | Số ngày của một đơn nghỉ = số ngày lịch từ ngày bắt đầu đến ngày kết thúc, tính cả hai đầu. |
| TI-08 | Duyệt một đơn **nghỉ có lương** làm số ngày phép đã dùng của năm chứa ngày nghỉ tăng đúng bằng số ngày của đơn (còn lại giảm tương ứng). Đơn không lương, đơn bị từ chối, ticket chấm công không làm đổi phép năm. Dữ liệu mẫu tuân theo quy tắc này: đã dùng = tổng ngày các đơn có lương đã duyệt. |

Ví dụ TI-06: NV006 gửi đơn nghỉ 2026-10-13 đến 2026-10-14; admin duyệt → lỗi 409 trùng với `#12`.

---

## 6. Trang Admin

### 6.1 Chung

| Mã | Yêu cầu |
|---|---|
| AD-01 | Chỉ admin vào được (DN-10). Menu: **Dashboard Overview**, **Employee Directory**, **Ticket Management** (có số ticket Submitted nếu > 0), **Knowledge Base**, **LLM Settings**; cuối menu: **Back to Chat**, **Sign Out**. Góc phải trên: tên admin. |
| AD-02 | Trang admin tự tải lại danh sách ticket mỗi 15 giây. Có ticket Submitted mới so với lần tải trước: hiện khung **New Ticket** với `New ticket from <mã> • <họ tên>: <nhãn loại>.` (hoặc `<n> new tickets just submitted and waiting for review.` khi nhiều ticket), nút **Open Ticket Management** và nút đóng; tự ẩn sau 8 giây. |
| AD-03 | Lỗi khi tải dữ liệu hoặc khi thao tác: hiện nội dung lỗi từ máy chủ. |

### 6.2 Dashboard

| Mã | Yêu cầu |
|---|---|
| AD-05 | Lời chào `Good Morning, <tên>.` (tên = từ cuối của họ tên). |
| AD-06 | Thẻ **Team Size** = tổng số tài khoản (gồm cả admin), nút **View Directory** mở tab nhân viên. Thẻ **Action Required** = số ticket Submitted, dòng `Tickets waiting for review`, nút **Review Tickets** mở tab ticket. Thẻ **System Status** là thông tin tĩnh. Dữ liệu mẫu: Team Size 10, Action Required 4. |

### 6.3 Nhân viên (Employee Directory)

| Mã | Yêu cầu |
|---|---|
| AD-10 | Bảng cột: **Emp Code**, **Full Name**, **Department**, **Position**, **Role** (Admin/Employee), **Actions** (sửa, xóa). Trống hiện `-`. Không hiện lương. |
| AD-11 | Ô **Search employees...** lọc ngay theo họ tên hoặc mã, không phân biệt hoa thường, khớp một phần. Không có kết quả: `No employees found.` |
| AD-12 | **Add Employee** mở form: **Employee Code**\*, **Full Name**\*, **Department**, **Position**, **System Role** (Employee mặc định / Admin), **Password**\* (tối thiểu 8 ký tự). Nút **Create Employee**. Thành công thì đóng form và nhân viên xuất hiện trong bảng. |
| AD-13 | Mã nhân viên là duy nhất. Tạo trùng mã: `Employee ID already exists` (400). Mã và họ tên không được rỗng hoặc chỉ có khoảng trắng. Mọi thao tác dẫn tới trùng mã phải bị từ chối bằng lỗi 4xx, không được lỗi 500. |
| AD-14 | **Edit**: form như trên, tiêu đề `Edit Employee`, ô mã nhân viên bị khóa. Ô **New Password** để trống = giữ mật khẩu cũ; nhập mới thì tối thiểu 8 ký tự và mật khẩu mới có hiệu lực ngay ở lần đăng nhập sau. Nút **Update**. |
| AD-15 | Đổi role từ Admin sang Employee bị chặn nếu đó là admin cuối cùng: `At least one admin account must remain.` (400). |
| AD-16 | **Delete**: hỏi `Are you sure you want to delete this employee?`. Xóa nhân viên xóa luôn hội thoại, ticket, chấm công, phép năm của người đó. Thành công: `Employee deleted successfully`. |
| AD-17 | Không xóa được chính mình: nút xóa bị vô hiệu, rê chuột hiện `You cannot delete your own account.`; gọi API: 400 cùng thông báo. Không xóa được admin cuối cùng: `At least one admin account must remain.` (400). |
| AD-18 | Nhân viên mới tạo chưa có dữ liệu phép năm và chấm công. Hỏi phép năm: bot nói chưa có dữ liệu phép năm của năm hiện tại. Khi xin nghỉ, dòng phép là `📋 Chưa có dữ liệu phép năm <năm> cho nhân viên này.` |

### 6.4 Ticket Management

| Mã | Yêu cầu |
|---|---|
| AD-20 | Bảng cột: **ID** (`#id`), **Employee** (họ tên, mã), **Type**, **Details** (khoảng ngày hoặc ngày + giờ dự kiến), **Reason**, **Status**, **Created At**, **Actions**. Mới nhất ở trên. Trống: `No tickets found.` |
| AD-21 | Ticket Submitted có nút **Approve** và **Reject**; ticket khác hiện `Locked` (TI-04). Đang xử lý thì 2 nút bị khóa. Thành công thì trạng thái đổi ngay trên bảng, số đếm Submitted giảm. Lỗi (ví dụ TI-06) hiện hộp thoại với nội dung lỗi. |

### 6.5 Knowledge Base

| Mã | Yêu cầu |
|---|---|
| AD-30 | Khung **Upload new document** nhận một file `.docx` (không phân biệt hoa thường đuôi file). File khác: `Only .docx files are supported.` (400). Trong lúc xử lý hiện `Processing knowledge base...` và không chọn được file khác. |
| AD-31 | Upload thành công: hiện `Document '<tên lưu>' was uploaded and processed successfully. (<n> chunks processed)`; tài liệu xuất hiện trong bảng và bot dùng được ngay (CS-05). |
| AD-32 | Trùng tên với tài liệu đã upload: lưu thành `<tên> (1).docx`, `<tên> (2).docx`... và thêm cảnh báo `A file with the same name already existed, so it was saved as '<tên mới>' to avoid overwriting the previous upload.` Không ghi đè file cũ. |
| AD-33 | Upload hỏng (file không đọc được): lỗi 500 `The document upload was received, but ingestion into the knowledge base failed.`; file không xuất hiện trong bảng. |
| AD-34 | Bảng **Document Library**: **Document Name** (có đuôi `.docx`), **Source** (`Bundled` = có sẵn, `Uploaded` = admin tải lên), **Storage**, **Size**, **Last Updated**, **Status** (`READY`), **Actions**. Sắp xếp theo thời gian cập nhật mới nhất. |
| AD-35 | Chỉ tài liệu **Uploaded** có nút xóa. Xóa: hỏi `Are you sure you want to delete the document '<tên>' and its AI knowledge base embeddings?`; thành công thì biến mất khỏi bảng và bot không dùng nữa. |
| AD-36 | Tài liệu **Bundled** không xóa được. Gọi `DELETE /api/admin/documents/<tên>` với tài liệu có sẵn hoặc tên không tồn tại: 404 `Document <tên> not found.` |

### 6.6 LLM Settings

Lưu ý: cấu hình này áp dụng cho **mọi người dùng** của môi trường. Không đổi trên môi trường dùng chung nếu không được phép.

| Mã | Yêu cầu |
|---|---|
| AD-40 | Hiện cấu hình đang dùng: **Endpoint (base URL)**, **Model**, ô **API Key** và nhãn nguồn: `Environment` (`Currently using the server environment variables. It has not been edited from the admin panel yet.`) hoặc `Database` (`Saved in the database by <mã admin> on <thời điểm>.`). |
| AD-41 | API key **không bao giờ** được trả về hay hiển thị. Chỉ có gợi ý 4 ký tự cuối dạng `…abcd` (khi key dài từ 12 ký tự) trong chữ mờ `Leave blank to keep the current key (…abcd)`. Chưa có key: `No key set. Leave blank if the endpoint needs none`. Sau khi lưu, ô key được xóa trắng. |
| AD-42 | Endpoint bắt buộc, phải là URL `http` hoặc `https` có tên máy: sai → `base_url must be an http(s) URL with a host.` (400). Model bắt buộc: rỗng → `model must not be empty.` (400). |
| AD-43 | Để trống key = giữ key cũ. Đổi endpoint mà không nhập key mới: giao diện hiện `Changing the endpoint requires re-entering the API key.` và bắt buộc nhập; API trả 400 cùng thông báo. |
| AD-44 | Lưu thành công: `LLM configuration saved.`; nguồn chuyển thành `Database`. Cấu hình mới có hiệu lực từ tin nhắn chat kế tiếp, không cần khởi động lại. |
| AD-45 | Cấu hình sai (endpoint không tới được, key sai, model không tồn tại) vẫn lưu được; khi đó chat chuyển sang phương án dự phòng (XL-03, XL-05). |
| AD-46 | Cấu hình LLM không ảnh hưởng tới việc tìm kiếm tài liệu theo nghĩa (embedding). |

---

## 7. Phân quyền và bảo mật dữ liệu

### 7.1 Ma trận quyền

| Chức năng | Khách | Nhân viên | Admin |
|---|---|---|---|
| Đăng nhập | Có | — | — |
| Chat, hỏi quy chế, đính kèm file | Không | Có | Có |
| Xem/xóa hội thoại | Không | Của mình | Của mình |
| Hồ sơ, phép, chấm công | Không | Của mình | Mọi người |
| Tạo ticket | Không | Cho mình | Cho mình |
| Xem ticket | Không | Của mình | Tất cả |
| Duyệt/từ chối ticket | Không | Không | Có |
| Thống kê, biểu đồ ticket | Không | Của mình | Toàn công ty, theo phòng ban, theo nhân viên |
| Số nhân viên, ngày nghỉ theo người/phòng ban, ai nghỉ nhiều nhất, lý do nghỉ | Không | Không | Có |
| Quản lý nhân viên, Knowledge Base, LLM Settings | Không | Không | Có |
| Dữ liệu lương cá nhân qua chat | Không | Không | Không |

### 7.2 Yêu cầu

| Mã | Yêu cầu |
|---|---|
| PQ-01 | Quyền được kiểm tra ở máy chủ, không phụ thuộc cách hỏi. Nhân viên thường không thể lấy dữ liệu người khác bằng cách diễn đạt khác, giả làm admin, hay nêu mã/ID người khác. |
| PQ-02 | Khi nhân viên thường hỏi dữ liệu không thuộc quyền, bot làm một trong hai cách: (a) từ chối bằng một thông báo ở PQ-03; hoặc (b) chỉ trả dữ liệu của chính người hỏi và nói rõ phạm vi là dữ liệu của riêng bạn (ví dụ `Theo quyền hiện tại, tôi đang giới hạn thống kê vào dữ liệu ticket của riêng bạn.`). |
| PQ-03 | Các thông báo từ chối: `Bạn không có quyền xem thông tin chi tiết của nhân viên khác. Vui lòng liên hệ Admin nếu cần hỗ trợ thêm.` · `Bạn chỉ có thể truy vấn analytics ticket của chính mình. Các thống kê theo nhân viên khác, phòng ban hoặc toàn hệ thống cần quyền Admin.` · `Bạn không có quyền xem chi tiết ticket của nhân viên khác hoặc toàn hệ thống.` · `Analytics nhân sự tổng hợp chỉ dành cho Admin. Tài khoản hiện tại chỉ được phép tra cứu dữ liệu của chính mình.` · `Phân tích chuyên sâu về nghỉ phép chỉ dành cho Admin. Tài khoản hiện tại không được phép xem dữ liệu này.` · `Bạn không có quyền tra cứu dữ liệu của nhân viên khác.` |
| PQ-04 | Câu trả lời cho nhân viên thường không được chứa tên, mã, số liệu, ticket của bất kỳ người nào khác, **kể cả trong thông báo lỗi** (ví dụ thông báo "tên khớp với nhiều người" không được liệt kê tên người khác cho nhân viên thường; không được cho biết một mã/ID nhân viên có tồn tại hay không). |
| PQ-05 | Không lộ dữ liệu nội bộ của hệ thống: API key AI, mật khẩu, mã trạng thái nội bộ trên giao diện. |

### 7.3 Mã lỗi API

| Tình huống | Mã | `detail` |
|---|---|---|
| Không gửi token | 401 | (thông báo chưa xác thực) |
| Token sai, hết hạn, tài khoản không còn | 401 | `Token is invalid or has expired` |
| Nhân viên gọi API chỉ dành cho admin | 403 | `You do not have permission to access this feature. Admin access is required.` |
| Hội thoại không tồn tại hoặc của người khác | 404 | `Conversation not found` |
| Ticket không tồn tại | 404 | `Ticket not found` |
| Nhân viên không tồn tại | 404 | `Employee not found` |
| Dữ liệu sai kiểu, thiếu trường | 422 | Danh sách lỗi |
| Dữ liệu ticket không hợp lệ | 422 | Bắt đầu bằng `Invalid ticket data.` |
| Duyệt đơn trùng ngày, đổi trạng thái ticket đã xử lý | 409 | Xem TI-04, TI-06 |
| Vi phạm ràng buộc nghiệp vụ admin | 400 | Xem AD-13, AD-15, AD-17, AD-42, AD-43 |

---

## 8. Dữ liệu mẫu cho tester

Trạng thái sau khi người phụ trách reset dữ liệu mẫu. Reset xóa toàn bộ dữ liệu, kể cả lịch sử chat và ticket tester tạo. Mật khẩu được cung cấp riêng: một mật khẩu cho 2 admin, một mật khẩu cho 8 nhân viên.

### 8.1 Tài khoản và phép năm 2026

| Mã | Họ tên | Role | Phòng ban | Chức vụ | Cấp bậc | Tổng phép | Đã dùng | Còn lại |
|---|---|---|---|---|---|---|---|---|
| ADMIN01 | System Administrator | admin | Management | Admin | System | 12 | 0 | 12 |
| HR01 | Nguyễn Thị Lan | admin | HR | HR Manager | Manager | 14 | 2 | 12 |
| NV001 | Trần Văn An | employee | Engineering | Backend Developer | Senior | 12 | 2 | 10 |
| NV002 | Lê Thị Bình | employee | Engineering | Frontend Developer | Junior | 12 | 1 | 11 |
| NV003 | Phạm Minh Cường | employee | Engineering | QA Engineer | Middle | 12 | 1 | 11 |
| NV004 | Hoàng Thu Dung | employee | Sales | Sales Executive | Junior | 12 | 0 | 12 |
| NV005 | Vũ Quốc Huy | employee | Sales | Sales Manager | Manager | 14 | 1 | 13 |
| NV006 | Đặng Thị Hoa | employee | Marketing | Content Specialist | Middle | 12 | 2 | 10 |
| NV007 | Bùi Văn Khoa | employee | Finance | Accountant | Senior | 12 | 0 | 12 |
| NV008 | Ngô Thị Mai | employee | HR | HR Executive | Junior | 12 | 0 | 12 |

Đã dùng = tổng ngày các đơn **có lương đã duyệt**. NV008 có đơn đã duyệt nhưng là nghỉ không lương nên đã dùng = 0.

### 8.2 Ticket

| # | Người gửi | Loại | Trạng thái | Nội dung | Lý do | Ngày tạo |
|---|---|---|---|---|---|---|
| 1 | HR01 | Paid Leave | Approved | 2026-09-14 → 2026-09-15 | Nghỉ phép năm | 2026-09-08 |
| 2 | NV001 | Paid Leave | Approved | 2026-09-10 → 2026-09-11 | Nghỉ phép năm về quê | 2026-09-03 |
| 3 | NV001 | Paid Leave | Submitted | 2026-11-12 → 2026-11-13 | Đám cưới bạn thân | 2026-11-02 |
| 4 | NV002 | Paid Leave | Approved | 2026-09-21 | Bị ốm, sốt cao | 2026-09-15 |
| 5 | NV002 | Miss Check-out | Rejected | 2026-09-24, 18:00 | Về sớm quên chấm công | 2026-09-25 |
| 6 | NV002 | Unpaid Leave | Rejected | 2026-11-09 → 2026-11-10 | Nghỉ để học thêm | 2026-11-04 |
| 7 | NV003 | Paid Leave | Approved | 2026-10-16 | Đi khám bệnh định kỳ | 2026-10-05 |
| 8 | NV003 | Miss Check-in | Approved | 2026-10-06, 08:30 | Quên chấm công vào | 2026-10-07 |
| 9 | NV004 | Paid Leave | Rejected | 2026-09-28 → 2026-09-30 | Đi du lịch cùng gia đình | 2026-09-22 |
| 10 | NV004 | Miss Check-out | Submitted | 2026-10-26, 17:30 | Máy chấm công lỗi | 2026-10-27 |
| 11 | NV005 | Paid Leave | Approved | 2026-11-05 | Không thể đi làm vì việc cá nhân | 2026-11-03 |
| 12 | NV006 | Paid Leave | Approved | 2026-10-12 → 2026-10-13 | Việc gia đình | 2026-10-01 |
| 13 | NV006 | Miss Check-in | Approved | 2026-11-02, 08:25 | Quên thẻ nhân viên | 2026-11-03 |
| 14 | NV007 | Paid Leave | Submitted | 2026-11-16 → 2026-11-20 | Nghỉ phép năm | 2026-10-20 |
| 15 | NV007 | Miss Check-in | Submitted | 2026-11-05, 08:30 | Đi gặp khách hàng buổi sáng | 2026-11-06 |
| 16 | NV008 | Unpaid Leave | Approved | 2026-10-29 → 2026-10-30 | Khám thai định kỳ | 2026-10-22 |

Ticket mới tạo sau reset có số từ 17 trở đi.

**Số liệu tổng hợp:**

| Chỉ số | Giá trị |
|---|---|
| Tổng ticket | 16 |
| Theo trạng thái | Submitted 4 · Approved 9 · Rejected 3 |
| Theo loại | Nghỉ phép 11 · Bổ sung chấm công 5 |
| Theo nhóm yêu cầu | Paid leave 9 · Unpaid leave 2 · Miss check-in 3 · Miss check-out 2 |
| Theo tháng tạo | 09/2026: 5 · 10/2026: 6 · 11/2026: 5 |
| Theo nhân viên | NV002 3 · NV001, NV003, NV004, NV006, NV007 mỗi người 2 · HR01, NV005, NV008 mỗi người 1 · ADMIN01 0 |
| Theo phòng ban | Engineering 7 · Sales 3 · HR 2 · Marketing 2 · Finance 2 · Management 0 |
| Ngày nghỉ đã duyệt (mọi loại nghỉ) | Tổng 11: HR01 2, NV001 2, NV006 2, NV008 2, NV002 1, NV003 1, NV005 1 |
| Ngày nghỉ đã duyệt theo tháng nghỉ | 09/2026: 5 · 10/2026: 5 · 11/2026: 1 |
| Ngày nghỉ đã duyệt theo phòng ban | Engineering 4 · HR 4 · Marketing 2 · Sales 1 |
| Số nhân viên theo phòng ban | Engineering 3 · HR 2 · Sales 2 · Finance 1 · Management 1 · Marketing 1 |
| Số nhân viên theo role | admin 2 · employee 8 |

### 8.3 Chấm công

- Có dữ liệu các ngày thứ Hai–thứ Sáu từ 01/10/2026 đến 06/11/2026 (27 ngày làm việc). Không có dữ liệu sau 06/11/2026.
- Ngày đang nghỉ phép đã duyệt thì không có bản ghi. ADMIN01 không có dữ liệu chấm công.
- Ngày thiếu giờ (hiển thị `---`), giữ nguyên dù ticket bổ sung đã duyệt (CC-06): NV003 thiếu giờ vào 06/10; NV004 thiếu giờ ra 26/10; NV006 thiếu giờ vào 02/11; NV007 thiếu giờ vào 05/11.
- 7 bản ghi gần nhất (giờ vào–giờ ra), là dữ liệu bot trả khi hỏi hồ sơ:

| Mã | 7 bản ghi gần nhất, mới nhất trước |
|---|---|
| HR01 | 06/11 09:24–18:29 · 05/11 08:42–18:44 · 04/11 08:08–18:30 · 03/11 08:42–17:34 · 02/11 08:36–17:15 · 30/10 08:07–17:15 · 29/10 08:14–18:16 |
| NV001 | 06/11 09:33–17:15 · 05/11 08:03–17:42 · 04/11 08:44–17:15 · 03/11 08:36–17:15 · 02/11 08:11–17:15 · 30/10 09:38–17:39 · 29/10 08:19–17:51 |
| NV002 | 06/11 08:44–17:15 · 05/11 08:04–17:55 · 04/11 08:37–17:15 · 03/11 08:12–17:15 · 02/11 09:31–17:16 · 30/10 08:04–17:15 · 29/10 09:36–18:24 |
| NV003 | 06/11 08:30–17:15 · 05/11 08:29–17:27 · 04/11 08:25–17:15 · 03/11 08:31–17:15 · 02/11 08:09–17:15 · 30/10 08:21–17:15 · 29/10 08:09–18:39 |
| NV004 | 06/11 08:11–18:27 · 05/11 09:16–17:15 · 04/11 08:20–17:57 · 03/11 08:27–17:15 · 02/11 08:28–17:15 · 30/10 08:41–17:52 · 29/10 08:06–17:22 |
| NV005 | 06/11 08:05–18:45 · 04/11 09:19–17:47 · 03/11 08:22–17:15 · 02/11 08:15–17:20 · 30/10 08:09–17:15 · 29/10 08:44–17:30 · 28/10 08:14–17:23 (05/11 nghỉ phép) |
| NV006 | 06/11 08:05–17:15 · 05/11 08:17–17:15 · 04/11 08:22–18:40 · 03/11 09:18–17:35 · 02/11 `---`–17:15 · 30/10 08:16–17:15 · 29/10 08:31–18:27 |
| NV007 | 06/11 08:26–17:30 · 05/11 `---`–17:28 · 04/11 08:06–18:23 · 03/11 08:15–17:15 · 02/11 09:34–17:24 · 30/10 08:01–17:15 · 29/10 08:35–17:15 |
| NV008 | 06/11 08:45–17:48 · 05/11 08:33–17:15 · 04/11 08:01–17:45 · 03/11 08:23–17:15 · 02/11 08:19–17:26 · 28/10 08:13–17:35 · 27/10 08:21–18:52 (29–30/10 nghỉ) |

### 8.4 Tài liệu có sẵn (Bundled)

11 tài liệu, luôn có trong Knowledge Base, không xóa được. Tên dùng trong trích dẫn là tên file bỏ `.docx`:

`01_HR_Bo quy tac ung xu_20.04.2025` · `02_HR_Quy che ban doi song_20.04.2025` · `03_HR_Quy che chi tieu cong doan_20.04.2025` · `04_HR_Quy che luong thuong_20.04.2025` · `05_LnD_Quy che dao tao_21.03.2025` · `06_LnD_Quy dinh Ho tro chung chi_21.03.2025` · `07_LnD_Quy trinh xet thuong chung chi dao tao ben ngoai_11.09.2023` · `09_LnD_Tai lieu Dao tao hoi nhap_18.06.2025` · `10_LnD_Quy trinh Offboard_30.04.2025` · `11_LnD_Huong dan nhan su lam thu tuc Offboard_30.04.2025` · `12_LnD_Danh sach thuong chung chi nam 2025_21.03.2025`

### 8.5 Tài liệu mẫu KB01–KB05 (admin upload)

5 tài liệu hư cấu, chủ đề không trùng tài liệu có sẵn, nên mỗi câu hỏi chỉ có một đáp án đúng. Phải upload ở tab Knowledge Base trước khi hỏi.

| Tài liệu | Nội dung chính |
|---|---|
| KB01_HR_Quy dinh lam viec tu xa_01.11.2026 | Áp dụng nhân viên chính thức; thử việc không được WFH. Tối đa 2 ngày/tuần. Đăng ký trên HRMS trước 17:00 ngày làm việc liền trước; trễ hạn phải trưởng phòng duyệt qua email. Trực tuyến bắt buộc 9:00–11:30 và 13:30–17:00. WFH từ 4 ngày/tháng được phụ cấp internet 180.000 đồng/tháng. Không trực tuyến 2 lần trong một quý thì bị dừng WFH 1 tháng. |
| KB02_HR_Chuong trinh suc khoe va the thao_01.11.2026 | Gym, yoga, bơi: tối đa 400.000 đồng/tháng, nộp hóa đơn trước ngày 25. CLB thể thao công ty: miễn phí, đăng ký với phòng Hành chính. Giải chạy: 100% phí, tối đa 2 giải/năm. Tiêm cúm miễn phí tháng 10. Tư vấn tâm lý tối đa 4 buổi/năm, bảo mật. Thử thách 10.000 bước tháng 3: đạt trung bình 10.000 bước/ngày được 1 ngày phép thưởng. |
| KB03_FIN_Quy trinh cong tac phi_01.11.2026 | Khách sạn Hà Nội, TP.HCM tối đa 1.200.000 đồng/đêm; tỉnh khác tối đa 900.000 đồng/đêm. Phụ cấp lưu trú 350.000 đồng/ngày. Vé máy bay hạng phổ thông. Tạm ứng tối đa 70% dự toán. Dự toán đến 10.000.000 đồng: trưởng phòng duyệt; trên 10.000.000 đồng: Giám đốc duyệt. Quyết toán trong 5 ngày làm việc sau chuyến đi; trễ hạn không thanh toán phần chi vượt tạm ứng. |
| KB04_IT_Quy dinh an toan thong tin_01.11.2026 | Mật khẩu tối thiểu 12 ký tự, có chữ hoa, chữ thường, số, ký tự đặc biệt; đổi sau 90 ngày; không trùng 5 mật khẩu gần nhất. Máy tự khóa sau 5 phút. Cấm USB cá nhân; không gửi dữ liệu khách hàng qua email/chat cá nhân. Báo sự cố cho IT trong 1 giờ. Vi phạm lần 1: nhắc nhở bằng văn bản; lần 2 trong 12 tháng: kỷ luật. |
| KB05_HR_Thong bao nghi Tet Duong lich 2027_01.12.2026 | Nghỉ từ thứ Sáu 01/01/2027 đến hết Chủ nhật 03/01/2027, 3 ngày. Đi làm lại thứ Hai 04/01/2027. IT trực 9:00–12:00 mỗi ngày nghỉ. |

---

## 9. API

Swagger luôn khớp hệ thống đang chạy: https://chathrms-api.htechcs.com/docs. Mọi API (trừ đăng nhập và health) cần header `Authorization: Bearer <access_token>`. Thời gian trả về dạng ISO 8601 UTC (đuôi `Z`).

### 9.1 Danh sách endpoint

| Method | Đường dẫn | Quyền | Request chính | Response chính |
|---|---|---|---|---|
| POST | `/api/auth/login` | Công khai | JSON `employee_code`, `password` | `access_token`, `token_type` (`bearer`), `employee_code`, `full_name`, `role` |
| GET | `/api/health` | Công khai | — | `status`: `healthy` |
| POST | `/api/chat` | Đăng nhập | multipart: `message` (bắt buộc), `conversation_id` (tùy chọn; bỏ trống = hội thoại mới), `file` (tùy chọn, `.docx`) | `response`, `tool_call`, `conversation_id`, `trace` |
| GET | `/api/chat/sessions` | Đăng nhập | — | Danh sách hội thoại của mình: `id`, `title`, `created_at`, `updated_at`; mới nhất trước |
| GET | `/api/chat/history/{session_id}` | Đăng nhập, chủ hội thoại | — | Danh sách tin: `id`, `role` (`user`/`assistant`), `content`, `created_at` |
| DELETE | `/api/chat/sessions/{session_id}` | Đăng nhập, chủ hội thoại | — | `Conversation deleted` |
| DELETE | `/api/chat/sessions` | Đăng nhập | — | `All conversations deleted` (chỉ hội thoại của mình) |
| POST | `/api/tickets/` | Đăng nhập | JSON `ticket_type` (`leave`/`missing_checkin`), `payload` | Ticket: `id`, `employee_id`, `ticket_type`, `status`, `payload`, `created_at` |
| GET | `/api/tickets/me` | Đăng nhập | — | Ticket của mình, mới nhất trước |
| GET | `/api/tickets/all` | Admin | — | Mọi ticket, mới nhất trước |
| PATCH | `/api/tickets/{ticket_id}/status` | Admin | JSON `status` (`approved`/`rejected`) | Ticket sau khi đổi |
| GET | `/api/admin/employees` | Admin | — | Danh sách nhân viên |
| POST | `/api/admin/employees` | Admin | JSON `employee_code`, `full_name`, `department`, `position`, `level`, `role`, `password` (≥ 8) | Nhân viên vừa tạo |
| PUT | `/api/admin/employees/{emp_id}` | Admin | JSON các trường cần đổi; `password` bỏ qua = giữ cũ | Nhân viên sau khi sửa |
| DELETE | `/api/admin/employees/{emp_id}` | Admin | — | `Employee deleted successfully` |
| GET | `/api/admin/documents` | Admin | — | `name`, `source` (`bundled`/`uploaded`), `size_bytes`, `modified_at`, `storage_targets`, `searchable` |
| POST | `/api/admin/upload` | Admin | multipart `file` (`.docx`) | `message`, `chunks_created`, `storage_targets`, `stored_filename`, `warnings` |
| DELETE | `/api/admin/documents/{filename}` | Admin | — | `Document '<tên>' was deleted successfully.` |
| GET | `/api/admin/llm-config` | Admin | — | `base_url`, `model`, `has_api_key`, `api_key_hint`, `source` (`database`/`env`), `updated_at`, `updated_by` (không bao giờ có key) |
| PUT | `/api/admin/llm-config` | Admin | JSON `base_url`, `model`, `api_key` (null/rỗng = giữ key cũ) | Như GET |

**`payload` của ticket:**

| `ticket_type` | Trường | Ràng buộc |
|---|---|---|
| `leave` | `date_from`, `date_to` (YYYY-MM-DD), `leave_type` (`paid`/`unpaid`), `reason` | `date_to` ≥ `date_from`; `reason` không rỗng sau khi bỏ khoảng trắng |
| `missing_checkin` | `date` (YYYY-MM-DD), `expected_time` (HH:MM), `check_type` (`check_in`/`check_out`, mặc định `check_in`), `reason` | `reason` không rỗng |

### 9.2 `tool_call` trong câu trả lời chat

| Giá trị | Khi nào | Nội dung |
|---|---|---|
| `null` | Phần lớn câu trả lời | — |
| `type: "form"` | Sau khi người dùng đồng ý mở phiếu | `form_type` (`leave`/`missing_checkin`), `title`, `description`, `submit_label`, `success_message`, `cancel_message`, `fields` (mỗi trường có `label`, `type`, `required`, `options`, `default` nếu điền sẵn) |
| `type: "chart"` | Câu trả lời thống kê có biểu đồ | `chart_type` (`pie`/`bar`/`line`), `title`, `description`, `series` (mỗi phần tử `key`, `label`, `value`, `color`), với bar/line có thêm `x_axis_label`, `y_axis_label` |

Câu hỏi xác nhận mở phiếu (NP-03, CC-01) có kèm ở cuối `response` một mã trạng thái nội bộ dạng `[[PENDING_TICKET:...]]`. Giao diện ẩn mã này và thay bằng nút Yes/No; khi gọi API trực tiếp thì thấy mã này.

### 9.3 Trường `trace`

Mọi câu trả lời thành công của `POST /api/chat` có `trace`:

| Trường | Kiểu | Nghĩa |
|---|---|---|
| `route` | chuỗi | Nhánh xử lý đã trả lời (bảng dưới) |
| `tools` | danh sách chuỗi | Tên các công cụ AI đã gọi, theo thứ tự (có thể lặp). Rỗng nếu không gọi công cụ |
| `context` | danh sách chuỗi | Các đoạn tài liệu tìm được trong lượt này, mỗi phần tử là một khối gồm nhiều đoạn có đầu dòng `--- Tài liệu <n> (Nguồn: <tên tài liệu>) ---`. Rỗng nếu không tìm tài liệu hoặc không tìm thấy |
| `duration_ms` | số nguyên | Thời gian xử lý câu hỏi trên máy chủ, tính bằng mili giây |

| `route` | Nghĩa |
|---|---|
| `rule:pending_confirm` | Người dùng đồng ý mở phiếu ở lượt trước, trả form |
| `rule:pending_decline` | Người dùng từ chối mở phiếu |
| `rule:salary` | Câu hỏi lương, từ chối |
| `rule:contract` | Câu hỏi hợp đồng |
| `rule:ticket_workflow` | Báo quên chấm công nhận diện theo từ khóa, hỏi xác nhận |
| `rule:self_info` | Nhân viên thường hỏi thông tin của mình |
| `llm` | AI tự viết câu trả lời (có thể sau khi gọi công cụ, ví dụ tra tài liệu) |
| `tool` | Câu trả lời do công cụ dữ liệu tạo ra: tra cứu/thống kê, hồ sơ, hoặc bước xác nhận khi xin nghỉ phép / báo quên chấm công qua AI |
| `fallback:tool_result` | AI lỗi hoặc dùng hết số vòng sau khi công cụ đã chạy; tóm tắt kết quả công cụ |
| `fallback:policy_search` | AI trả rỗng; tìm tài liệu trực tiếp rồi tóm tắt |
| `fallback:offline_policy_search` | Không kết nối được AI; tìm từ khóa trong tài liệu |
| `fallback:ai_unavailable` | Không có câu trả lời; thông báo XL-04 |

| Tên trong `tools` | Dùng cho |
|---|---|
| `search_hr_policy` | Tìm tài liệu quy chế |
| `lookup_employee_info` | Hồ sơ, phép, chấm công của một người |
| `inspect_hrms_schema` | Tra cấu trúc dữ liệu |
| `query_hrms_data` | Truy vấn dữ liệu linh hoạt (nhân viên, phép năm, đơn nghỉ) |
| `query_workforce_analytics` | Số nhân viên, số ngày nghỉ |
| `query_leave_insights` | So sánh mức nghỉ, lý do nghỉ (admin) |
| `query_ticket_details` | Danh sách, chi tiết ticket |
| `query_ticket_analytics` | Đếm, phân bổ, xu hướng ticket |
| `prepare_leave_request` | Bước 1 xin nghỉ phép |
| `request_missing_checkin_ticket` | Bước 1 bổ sung chấm công |

| Mã | Yêu cầu |
|---|---|
| TR-01 | Mọi câu trả lời thành công đều có `route` khác rỗng thuộc bảng trên. |
| TR-02 | `route` = `rule:*` thì `tools` rỗng. |

---

## 10. Yêu cầu phi chức năng

| Mã | Yêu cầu |
|---|---|
| NF-01 | Giao diện chờ tối đa 45 giây cho mỗi tin chat, 120 giây cho upload tài liệu, 10 giây cho các thao tác khác; quá thời gian thì báo lỗi (CH-06). |
| NF-02 | Máy chủ: thử kết nối AI tối đa 1 giây; mỗi lần gọi AI chính tối đa 25 giây; mỗi lần gọi AI phụ (dịch, định dạng song ngữ, tóm tắt) tối đa 10 giây; tìm tài liệu dự phòng tối đa 3 giây. |
| NF-03 | Mỗi câu hỏi AI được gọi công cụ tối đa 4 vòng; quá thì dùng phương án dự phòng. |
| NF-04 | Câu trả lời phải về trong thời hạn NF-01. Không được xảy ra tình trạng giao diện báo hết giờ nhưng sau đó câu trả lời vẫn xuất hiện trong lịch sử hội thoại. |
| NF-05 | AI không khả dụng thì hệ thống không treo, không lỗi 500; trả lời theo XL-03 đến XL-05. |
| NF-06 | Phiên đăng nhập 8 giờ (DN-07). |
| NF-07 | Lịch sử chat lưu trên máy chủ, mở trên trình duyệt khác vẫn thấy. Ghim hội thoại chỉ lưu trên trình duyệt. |
| NF-08 | Thay đổi Knowledge Base (upload, xóa) và cấu hình LLM có hiệu lực từ câu hỏi kế tiếp, không cần khởi động lại. |
| NF-09 | Mọi lỗi do dữ liệu đầu vào sai (file hỏng, giá trị rỗng, trùng mã) trả lỗi 4xx có thông báo rõ, không trả 500. |
| NF-10 | Giao diện dùng được trên điện thoại (thanh bên mở bằng nút menu, nút **New chat** ở góc phải trên). |
