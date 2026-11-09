# Tài liệu mẫu cho Knowledge Base

5 file `.docx` hư cấu để admin upload ở tab Knowledge Base (`/admin`) rồi cho tester hỏi bot. Số liệu cố ý không trùng chủ đề với tài liệu có sẵn trong `publics/`, nên mỗi câu hỏi chỉ có một đáp án đúng.

| File | Điểm chính để hỏi |
|---|---|
| `KB01_HR_Quy dinh lam viec tu xa` | WFH tối đa 2 ngày/tuần; đăng ký trước 17:00 ngày làm việc liền trước; nhân viên thử việc không được WFH; trực tuyến 9:00–11:30 và 13:30–17:00; phụ cấp internet 180.000đ/tháng nếu WFH từ 4 ngày/tháng; vắng trực tuyến 2 lần/quý thì bị dừng WFH 1 tháng |
| `KB02_HR_Chuong trinh suc khoe va the thao` | Gym/yoga/bơi hỗ trợ tối đa 400.000đ/tháng, nộp hóa đơn trước ngày 25; giải chạy hỗ trợ 100% phí, tối đa 2 giải/năm; tiêm cúm miễn phí tháng 10; tư vấn tâm lý 4 buổi/năm; thử thách 10.000 bước tháng 3 thưởng 1 ngày phép |
| `KB03_FIN_Quy trinh cong tac phi` | Khách sạn Hà Nội/TP.HCM ≤ 1.200.000đ/đêm, tỉnh khác ≤ 900.000đ/đêm; phụ cấp lưu trú 350.000đ/ngày; tạm ứng ≤ 70%; dự toán > 10.000.000đ do Giám đốc duyệt; quyết toán trong 5 ngày làm việc |
| `KB04_IT_Quy dinh an toan thong tin` | Mật khẩu ≥ 12 ký tự, đổi sau 90 ngày, không trùng 5 mật khẩu gần nhất; tự khóa máy sau 5 phút; cấm USB cá nhân; báo sự cố cho IT trong 1 giờ |
| `KB05_HR_Thong bao nghi Tet Duong lich 2027` | Nghỉ 01/01/2027 (thứ Sáu) đến hết 03/01/2027, 3 ngày; đi làm lại thứ Hai 04/01/2027; IT trực 9:00–12:00 |

Câu hỏi mẫu:

- Tôi đang thử việc thì có được làm việc từ xa không? → Không.
- Đi công tác Đà Nẵng thì khách sạn được tối đa bao nhiêu một đêm? → 900.000đ.
- Mật khẩu phải đổi sau bao lâu? → 90 ngày.
- Công ty hỗ trợ tiền tập gym bao nhiêu? → Tối đa 400.000đ/tháng.
- Tết Dương lịch 2027 nghỉ đến ngày nào? → Hết Chủ nhật 03/01/2027, thứ Hai 04/01 đi làm lại.

## Bài thực hành xóa KB

1. Upload `KB05`, hỏi "Tết Dương lịch 2027 nghỉ đến ngày nào?": bot trả lời có ngày 03/01/2027.
2. Xóa `KB05` ở tab Knowledge Base, hỏi lại câu trên: bot không còn trả lời được từ tài liệu đó.
3. Tài liệu có sẵn (nguồn `publics/`) không có nút xóa; gọi thẳng `DELETE /api/admin/documents/<tên file>` trả 404. Nhân viên không phải admin gọi API này nhận 403.

File được sinh bằng python-docx; sửa nội dung thì tạo lại file `.docx` và upload lại (trùng tên sẽ được lưu thành tên mới).
