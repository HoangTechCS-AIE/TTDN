"""LangChain Tools for the ChatHRMS Agent.

These tools are called by the LLM via Function Calling to:
1. Search HR policies (RAG)
2. Query employee personal info (DB)
3. Trigger ticket creation form (GenUI)
"""

from langchain_core.tools import tool

from app.agent.employee_lookup import build_employee_lookup_result
from app.agent.hrms_data_query import build_hrms_data_query_result
from app.agent.leave_insights import build_leave_insights_query_result
from app.agent.ticket_details import build_ticket_detail_query_result
from app.agent.ticket_workflows import (
    WORKFLOW_KEY_LEAVE,
    WORKFLOW_KEY_MISSING_CHECKIN,
    build_ticket_workflow_result,
)
from app.agent.ticket_analytics import build_ticket_analytics_query_result
from app.agent.workforce_analytics import build_workforce_analytics_query_result
from app.services.hrms_data_service import describe_hrms_schema
from app.services.rag_service import search_policies


@tool
def search_hr_policy(query: str) -> str:
    """Tìm kiếm thông tin trong các tài liệu chính sách, nội quy, quy chế của công ty.

    Sử dụng tool này khi nhân viên hỏi về:
    - Quy chế lương thưởng, thưởng tết
    - Bộ quy tắc ứng xử
    - Quy chế đào tạo, chứng chỉ
    - Quy trình onboard/offboard
    - Ban đời sống, chi tiêu công đoàn
    - Bất kỳ chính sách nội bộ nào khác

    QUAN TRỌNG:
    1. Hãy tạo một từ khóa tìm kiếm (search query) ngắn gọn, súc tích thay vì truyền nguyên câu hỏi của người dùng.
       Ví dụ: User hỏi "Năm nay được nghỉ mấy ngày phép vậy em?" -> query = "số ngày nghỉ phép năm"
    2. Nếu câu hỏi có nhiều khía cạnh, HÃY GỌI TOOL NHIỀU LẦN với các từ khóa khác nhau.
       Ví dụ: User hỏi "điều kiện và trách nhiệm đào tạo" -> gọi 2 lần:
         - Lần 1: query = "điều kiện tham gia đào tạo nội bộ"
         - Lần 2: query = "trách nhiệm học viên đào tạo"

    Args:
        query: TỪ KHÓA TÌM KIẾM NGẮN GỌN (tối đa 5-7 từ), không chứa stop words
    """
    return search_policies(query, k=10)


@tool
def lookup_employee_info(
    employee_scope: str = "self",
    employee_id: int | None = None,
    employee_name: str = "",
) -> str:
    """Tra cứu thông tin nhân sự chi tiết từ hệ thống HR.

    Thông tin bao gồm: họ tên, phòng ban, chức vụ, cấp bậc,
    số ngày phép còn lại, lịch sử chấm công gần đây.

    Sử dụng tool này khi nhân viên hỏi về:
    - Thông tin hồ sơ của bản thân
    - Thông tin của một nhân viên cụ thể (Admin only)
    - Số ngày nghỉ phép còn lại
    - Giờ check-in / check-out gần đây

    QUAN TRỌNG:
    - Dùng tool này cho TRA CỨU HỒ SƠ CHI TIẾT của một người cụ thể.
    - Không dùng tool này cho các câu hỏi tổng hợp như bao nhiêu nhân viên, ai nghỉ nhiều nhất, breakdown theo phòng ban, biểu đồ, thống kê hàng loạt.
    - Nếu Role = `admin`, có thể dùng `employee_scope="employee"` cùng `employee_id` hoặc `employee_name`.
    - Nếu Role khác `admin`, chỉ dùng `employee_scope="self"`.

    Args:
        employee_scope: `self` hoặc `employee`.
        employee_id: ID nhân viên nếu đã biết chính xác.
        employee_name: Tên hoặc mã nhân viên nếu user hỏi đích danh.
    """
    return build_employee_lookup_result(
        employee_scope=employee_scope,
        employee_id=employee_id,
        employee_name=employee_name,
    )


@tool
def inspect_hrms_schema(
    topic: str = "",
    tables: str = "",
    columns: str = "",
) -> str:
    """Tra cứu schema DB HRMS và ý nghĩa business của từng field.

    Dùng tool này khi:
    - Chưa chắc bảng/cột nào đang biểu diễn đúng khái niệm user hỏi.
    - User hỏi hệ thống có bao nhiêu bảng, bao nhiêu trường, field đó dùng để làm gì.
    - Cần map khái niệm business như "đã nghỉ rồi", "đang chờ duyệt nghỉ", "còn phép", "thiếu chấm công"
      sang field DB thật.

    Ví dụ:
    - "đã nghỉ rồi" -> thường xem `leave_balance.used_days > 0`
    - "đang chờ duyệt nghỉ" -> `tickets.ticket_type='leave'` + `tickets.status='submitted'`
    - "còn phép" -> `leave_balance.total_days - leave_balance.used_days`

    Args:
        topic: Khái niệm business hoặc câu hỏi ngắn cần map sang field DB.
        tables: Danh sách bảng, phân tách bởi dấu phẩy nếu đã biết phạm vi.
        columns: Danh sách cột, phân tách bởi dấu phẩy nếu muốn xem chi tiết.
    """
    return describe_hrms_schema(
        topic=topic,
        tables=tables,
        columns=columns,
    )


@tool
def query_hrms_data(
    dataset: str = "leave_balance",
    metric: str = "row_count",
    group_by: str = "none",
    answer_style: str = "auto",
    chart_type: str = "auto",
    employee_scope: str = "all",
    employee_id: int | None = None,
    employee_name: str = "",
    department: str = "",
    role: str = "",
    status: str = "",
    leave_type: str = "",
    year: int | None = None,
    date_from: str = "",
    date_to: str = "",
    relative_period: str = "",
    only_nonzero: bool = False,
    top_n: int | None = None,
) -> str:
    """Chuẩn bị truy vấn dữ liệu HRMS linh hoạt dựa trên field thực tế trong DB.

    Dùng tool này khi:
    - Câu hỏi dữ liệu không khớp hoàn toàn với các tool analytics sẵn có.
    - Cần liệt kê những nhân viên/nhóm dữ liệu thỏa một điều kiện field cụ thể.
    - Cần trả lời dựa trên field DB như `used_days`, `status`, `leave_type`, `department`, `role`.
    - Cần vẽ biểu đồ trực tiếp từ dữ liệu vừa truy vấn.

    QUAN TRỌNG:
    - Nếu chưa chắc field nào đúng, hãy gọi `inspect_hrms_schema` trước.
    - "đã nghỉ rồi" thường map thành:
      `dataset="leave_balance"`, `metric="used_days"`, `group_by="employee"`, `answer_style="list"`, `only_nonzero=true`
    - "đang chờ nghỉ/đang chờ duyệt nghỉ" thường map thành:
      `dataset="leave_tickets"`, `metric="row_count"`, `status="submitted"`
    - "đã duyệt nghỉ bao nhiêu ngày" thường map thành:
      `dataset="leave_tickets"`, `metric="leave_days"`, `status="approved"`
    - Nếu user muốn danh sách tên người, ưu tiên `answer_style="list"`.
    - Chart hiện chỉ hỗ trợ `pie`, `bar`, `line`.
      - `bar`: so sánh theo nhân viên hoặc phòng ban
      - `pie`: phân bổ theo trạng thái/nhóm nhỏ
      - `line`: xu hướng theo năm/thời gian

    Giá trị hợp lệ:
    - dataset: `employees`, `leave_balance`, `leave_tickets`
    - metric: `row_count`, `used_days`, `remaining_days`, `total_days`, `leave_days`
    - group_by: `none`, `employee`, `department`, `role`, `status`, `leave_type`, `year`
    - answer_style: `auto`, `summary`, `list`
    - chart_type: `auto`, `none`, `pie`, `bar`, `line`
    - employee_scope: `self`, `employee`, `all`
    - status: `submitted`, `approved`, `rejected`
    - leave_type: `paid`, `unpaid`
    - relative_period: `today`, `yesterday`, `this_week`, `last_week`, `this_month`, `last_month`,
      `this_quarter`, `last_quarter`, `this_year`, `last_year`

    Args:
        dataset: Bộ dữ liệu cần đọc.
        metric: Chỉ số cần tính.
        group_by: Chiều gom nhóm.
        answer_style: Kiểu trả lời mong muốn.
        chart_type: Kiểu biểu đồ mong muốn hoặc `auto`.
        employee_scope: Phạm vi dữ liệu nhân viên.
        employee_id: ID nhân viên nếu hỏi đích danh một người.
        employee_name: Tên hoặc mã nhân viên nếu hỏi đích danh.
        department: Tên phòng ban cần lọc.
        role: Role nhân viên cần lọc.
        status: Trạng thái ticket cần lọc.
        leave_type: Loại nghỉ phép `paid` hoặc `unpaid`.
        year: Năm quỹ phép nếu dùng `leave_balance`.
        date_from: Ngày bắt đầu lọc (YYYY-MM-DD).
        date_to: Ngày kết thúc lọc (YYYY-MM-DD).
        relative_period: Kỳ thời gian tương đối để backend resolve deterministic.
        only_nonzero: Chỉ giữ lại các nhóm có giá trị > 0.
        top_n: Giới hạn số nhóm hiển thị lớn nhất.
    """
    return build_hrms_data_query_result(
        dataset=dataset,
        metric=metric,
        group_by=group_by,
        answer_style=answer_style,
        chart_type=chart_type,
        employee_scope=employee_scope,
        employee_id=employee_id,
        employee_name=employee_name,
        department=department,
        role=role,
        status=status,
        leave_type=leave_type,
        year=year,
        date_from=date_from,
        date_to=date_to,
        relative_period=relative_period,
        only_nonzero=only_nonzero,
        top_n=top_n,
    )


@tool
def query_workforce_analytics(
    metric: str = "employee_count",
    group_by: str = "none",
    chart_type: str = "auto",
    employee_scope: str = "all",
    employee_id: int | None = None,
    employee_name: str = "",
    department: str = "",
    status: str = "",
    date_from: str = "",
    date_to: str = "",
    relative_period: str = "",
    compare_previous: bool = False,
    top_n: int | None = None,
) -> str:
    """Chuẩn bị truy vấn analytics nhân sự có cấu trúc cho agent.

    Dùng tool này khi người dùng hỏi về:
    - Hiện có bao nhiêu nhân viên
    - Số lượng nhân viên theo phòng ban
    - Nhân viên nào đang nghỉ nhiều nhất
    - Tổng số ngày nghỉ đã duyệt theo nhân viên hoặc theo phòng ban
    - Biểu đồ headcount hoặc biểu đồ phân bổ nghỉ phép

    QUAN TRỌNG:
    - Đây là tool CHÍNH cho mọi câu hỏi dữ liệu nhân sự tổng hợp ngoài phạm vi ticket count.
    - Dùng `metric="employee_count"` cho các câu hỏi headcount, số lượng nhân viên.
    - Dùng `metric="leave_days"` cho các câu hỏi về số ngày nghỉ, ai nghỉ nhiều nhất, phân bổ ngày nghỉ.
    - KHÔNG dùng tool này khi admin hỏi vì sao một nhân viên nghỉ nhiều hoặc muốn tổng hợp lý do nghỉ từ nội dung đơn.
      Khi đó hãy dùng tool `query_leave_insights`.
    - Nếu user hỏi "ai nghỉ nhiều nhất", mặc định dùng `group_by="employee"`.
    - Nếu user hỏi phân bổ hoặc breakdown theo phòng ban, dùng `group_by="department"`.
    - Nếu user chỉ hỏi tổng số nhân viên hoặc tổng số ngày nghỉ, dùng `group_by="none"`.
    - Nếu user nói các mốc như hôm nay, tuần này, tháng này, tháng trước..., ưu tiên dùng `relative_period`.
    - Với Admin:
      - có thể dùng `employee_scope="all"` để xem toàn công ty
      - có thể dùng `employee_scope="employee"` + `employee_id` hoặc `employee_name`
      - có thể lọc `department`
    - Với nhân viên thường:
      - CHỈ dùng `employee_scope="self"`
      - không dùng `group_by="employee"` hoặc `group_by="department"` cho dữ liệu tổng hợp

    Giá trị hợp lệ:
    - metric: `employee_count`, `leave_days`
    - group_by: `none`, `employee`, `department`
    - chart_type: `auto`, `none`, `pie`, `bar`, `line`
    - employee_scope: `self`, `employee`, `all`
    - status: `submitted`, `approved`, `rejected`
    - relative_period: `today`, `yesterday`, `this_week`, `last_week`, `this_month`, `last_month`,
      `this_quarter`, `last_quarter`, `this_year`, `last_year`

    Args:
        metric: Chỉ số cần thống kê.
        group_by: Chiều gom nhóm cho thống kê.
        chart_type: Kiểu biểu đồ mong muốn hoặc `auto`.
        employee_scope: Phạm vi dữ liệu nhân sự.
        employee_id: ID nhân viên nếu hỏi đích danh một người.
        employee_name: Tên nhân viên nếu hỏi đích danh một người.
        department: Tên phòng ban cần lọc.
        status: Trạng thái ticket nghỉ phép cần lọc.
        date_from: Ngày bắt đầu lọc theo khoảng nghỉ (YYYY-MM-DD).
        date_to: Ngày kết thúc lọc theo khoảng nghỉ (YYYY-MM-DD).
        relative_period: Kỳ thời gian tương đối để backend resolve deterministic.
        compare_previous: Cờ dự phòng cho mở rộng so sánh kỳ trước.
        top_n: Giới hạn số nhóm hiển thị lớn nhất.
    """
    return build_workforce_analytics_query_result(
        metric=metric,
        group_by=group_by,
        chart_type=chart_type,
        employee_scope=employee_scope,
        employee_id=employee_id,
        employee_name=employee_name,
        department=department,
        status=status,
        date_from=date_from,
        date_to=date_to,
        relative_period=relative_period,
        compare_previous=compare_previous,
        top_n=top_n,
    )


@tool
def query_leave_insights(
    analysis_type: str = "comparison_chart",
    chart_type: str = "auto",
    employee_scope: str = "all",
    employee_id: int | None = None,
    employee_name: str = "",
    department: str = "",
    status: str = "",
    date_from: str = "",
    date_to: str = "",
    relative_period: str = "",
    top_n: int | None = None,
) -> str:
    """Chuẩn bị truy vấn phân tích nghỉ phép chuyên biệt cho Admin.

    Dùng tool này khi admin hỏi về:
    - Vẽ biểu đồ so sánh mức độ nghỉ giữa các nhân viên
    - Xếp hạng mức độ nghỉ của từng người
    - Vì sao một nhân viên nghỉ nhiều
    - Tổng hợp lý do nghỉ từ phần `reason` trong các đơn nghỉ của một nhân viên

    QUAN TRỌNG:
    - Đây là tool CHÍNH cho các câu hỏi "nghỉ nhiều như thế nào" và "vì sao nghỉ nhiều".
    - Nếu user muốn biểu đồ so sánh mức độ nghỉ giữa các nhân viên, dùng `analysis_type="comparison_chart"`.
    - Nếu user muốn giải thích lý do nghỉ của một người cụ thể, dùng `analysis_type="reason_summary"` và phải chỉ rõ `employee_id`
      hoặc `employee_name`.
    - Khi user hỏi "tại sao nghỉ nhiều", mặc định ưu tiên `status="approved"` nếu họ không nói rõ trạng thái khác,
      vì đây là số ngày nghỉ thực tế đã được chấp nhận.
    - Có thể lọc thêm theo `relative_period`, `date_from` / `date_to`, `department`, và `top_n`.

    Giá trị hợp lệ:
    - analysis_type: `comparison_chart`, `reason_summary`
    - chart_type: `auto`, `none`, `pie`, `bar`, `line`
    - employee_scope: `employee`, `all`
    - status: `submitted`, `approved`, `rejected`
    - relative_period: `today`, `yesterday`, `this_week`, `last_week`, `this_month`, `last_month`,
      `this_quarter`, `last_quarter`, `this_year`, `last_year`

    Args:
        analysis_type: Loại phân tích nghỉ phép cần thực hiện.
        chart_type: Kiểu biểu đồ mong muốn khi vẽ chart.
        employee_scope: Phạm vi dữ liệu cần xem.
        employee_id: ID nhân viên nếu đã biết chính xác.
        employee_name: Tên hoặc mã nhân viên nếu user hỏi đích danh.
        department: Tên phòng ban cần lọc.
        status: Trạng thái đơn nghỉ cần lọc.
        date_from: Ngày bắt đầu lọc theo khoảng nghỉ (YYYY-MM-DD).
        date_to: Ngày kết thúc lọc theo khoảng nghỉ (YYYY-MM-DD).
        relative_period: Kỳ thời gian tương đối để backend resolve deterministic.
        top_n: Giới hạn số nhân viên hiển thị lớn nhất trên chart.
    """
    return build_leave_insights_query_result(
        analysis_type=analysis_type,
        chart_type=chart_type,
        employee_scope=employee_scope,
        employee_id=employee_id,
        employee_name=employee_name,
        department=department,
        status=status,
        date_from=date_from,
        date_to=date_to,
        relative_period=relative_period,
        top_n=top_n,
    )


@tool
def query_ticket_details(
    employee_scope: str = "all",
    employee_id: int | None = None,
    employee_name: str = "",
    department: str = "",
    ticket_id: int | None = None,
    ticket_type: str = "",
    status: str = "",
    date_from: str = "",
    date_to: str = "",
    relative_period: str = "",
    top_n: int | None = None,
) -> str:
    """Chuẩn bị truy vấn chi tiết ticket ở mức từng bản ghi cho agent.

    Dùng tool này khi người dùng hỏi về:
    - Hiện đang có những ticket nào chờ duyệt
    - Ai là người gửi ticket
    - Nội dung ticket là gì, lý do là gì
    - Đơn nghỉ đó từ ngày nào đến ngày nào
    - Ticket đó thuộc loại gì, trạng thái gì

    QUAN TRỌNG:
    - Đây là tool CHÍNH cho mọi câu hỏi chi tiết từng ticket hoặc danh sách ticket cụ thể.
    - Không dùng tool này cho biểu đồ, breakdown, tỷ lệ, xu hướng hay thống kê tổng hợp.
    - Nếu user nói "ticket đó", "đơn đó", "nội dung là gì", hãy ưu tiên giữ cùng phạm vi với ngữ cảnh gần nhất trong hội thoại.
    - Nếu user hỏi ticket đang chờ duyệt, thường sẽ cần `status="submitted"`.
    - Với admin:
      - có thể dùng `employee_scope="all"` để xem toàn hệ thống
      - có thể dùng `employee_scope="employee"` + `employee_id` hoặc `employee_name`
      - có thể lọc `department`
    - Với nhân viên thường:
      - CHỈ dùng `employee_scope="self"`

    Giá trị hợp lệ:
    - employee_scope: `self`, `employee`, `all`
    - ticket_type: `leave`, `missing_checkin`
    - status: `submitted`, `approved`, `rejected`
    - relative_period: `today`, `yesterday`, `this_week`, `last_week`, `this_month`, `last_month`,
      `this_quarter`, `last_quarter`, `this_year`, `last_year`

    Args:
        employee_scope: Phạm vi dữ liệu ticket cần xem.
        employee_id: ID nhân viên nếu hỏi đích danh.
        employee_name: Tên hoặc mã nhân viên nếu hỏi đích danh.
        department: Tên phòng ban cần lọc.
        ticket_id: ID ticket nếu user nhắc đúng một ticket cụ thể.
        ticket_type: Loại ticket `leave` hoặc `missing_checkin`.
        status: Trạng thái ticket.
        date_from: Ngày bắt đầu lọc theo thời gian tạo ticket (YYYY-MM-DD).
        date_to: Ngày kết thúc lọc theo thời gian tạo ticket (YYYY-MM-DD).
        relative_period: Kỳ thời gian tương đối để backend resolve deterministic.
        top_n: Giới hạn số ticket hiển thị.
    """
    return build_ticket_detail_query_result(
        employee_scope=employee_scope,
        employee_id=employee_id,
        employee_name=employee_name,
        department=department,
        ticket_id=ticket_id,
        ticket_type=ticket_type,
        status=status,
        date_from=date_from,
        date_to=date_to,
        relative_period=relative_period,
        top_n=top_n,
    )


@tool
def query_ticket_analytics(
    metric: str = "count",
    group_by: str = "none",
    chart_type: str = "auto",
    employee_scope: str = "all",
    employee_id: int | None = None,
    employee_name: str = "",
    department: str = "",
    status: str = "",
    date_from: str = "",
    date_to: str = "",
    relative_period: str = "",
    compare_previous: bool = False,
    top_n: int | None = None,
) -> str:
    """Chuẩn bị truy vấn analytics ticket có cấu trúc cho agent.

    Dùng tool này khi người dùng hỏi về:
    - Tổng số lượng ticket
    - Phân bổ ticket theo loại, nhóm, trạng thái
    - Biểu đồ ticket, pie chart, bar chart, line chart
    - So sánh ticket theo tháng, xu hướng theo thời gian
    - Breakdown ticket theo nhân viên hoặc phòng ban

    QUAN TRỌNG:
    - Đây là tool CHÍNH cho mọi câu hỏi thống kê/biểu đồ ticket. Không tự trả lời bằng suy đoán.
    - KHÔNG dùng tool này cho các câu hỏi chi tiết từng ticket như ai gửi, nội dung là gì, lý do là gì, nghỉ từ ngày nào.
      Với các câu hỏi đó, hãy dùng `query_ticket_details`.
    - Nếu user muốn vẽ biểu đồ nhưng không nêu rõ chiều phân tích, mặc định dùng `group_by="ticket_category"`.
    - Nếu user chỉ hỏi tổng số ticket, dùng `group_by="none"` và `chart_type="none"` trừ khi họ yêu cầu biểu đồ.
    - Với xu hướng theo thời gian hoặc so sánh theo tháng, dùng `group_by="created_month"`.
    - Nếu user hỏi theo mốc tương đối như hôm nay, hôm qua, tuần này, tuần trước, tháng này, tháng trước, quý này, năm nay...
      thì ƯU TIÊN dùng `relative_period` thay vì tự tính `date_from` / `date_to`.
    - Nếu user muốn so sánh với kỳ trước liền kề, đặt `compare_previous=true`.
      Ví dụ:
      - "so sánh ticket tháng này và tháng trước" -> `relative_period="this_month"`, `compare_previous=true`
      - "ticket tuần trước" -> `relative_period="last_week"`
    - Với admin:
      - có thể dùng `employee_scope="all"` để xem toàn hệ thống
      - có thể dùng `employee_scope="employee"` + `employee_id` hoặc `employee_name`
    - Với nhân viên thường:
      - CHỈ dùng `employee_scope="self"`
      - không dùng `group_by="employee"` hoặc `group_by="department"`

    Giá trị hợp lệ:
    - metric: `count`
    - group_by: `none`, `ticket_type`, `ticket_category`, `status`, `employee`, `department`, `created_month`
    - chart_type: `auto`, `none`, `pie`, `bar`, `line`
    - employee_scope: `self`, `employee`, `all`
    - status: `submitted`, `approved`, `rejected`
    - relative_period: `today`, `yesterday`, `this_week`, `last_week`, `this_month`, `last_month`,
      `this_quarter`, `last_quarter`, `this_year`, `last_year`

    Args:
        metric: Chỉ số cần thống kê.
        group_by: Chiều gom nhóm cho thống kê.
        chart_type: Kiểu biểu đồ mong muốn hoặc `auto`.
        employee_scope: Phạm vi dữ liệu nhân viên.
        employee_id: ID nhân viên nếu hỏi đích danh một người.
        employee_name: Tên nhân viên nếu hỏi đích danh một người.
        department: Tên phòng ban cần lọc.
        status: Trạng thái ticket cần lọc.
        date_from: Ngày bắt đầu lọc theo thời gian tạo ticket (YYYY-MM-DD).
        date_to: Ngày kết thúc lọc theo thời gian tạo ticket (YYYY-MM-DD).
        relative_period: Kỳ thời gian tương đối để backend resolve deterministic.
        compare_previous: So sánh với kỳ liền trước tương ứng.
        top_n: Giới hạn số nhóm hiển thị lớn nhất.
    """
    return build_ticket_analytics_query_result(
        metric=metric,
        group_by=group_by,
        chart_type=chart_type,
        employee_scope=employee_scope,
        employee_id=employee_id,
        employee_name=employee_name,
        department=department,
        status=status,
        date_from=date_from,
        date_to=date_to,
        relative_period=relative_period,
        compare_previous=compare_previous,
        top_n=top_n,
    )


@tool
def prepare_leave_request(date_from: str, date_to: str, reason: str) -> str:
    """Chuẩn bị yêu cầu nghỉ phép cho nhân viên.

    QUAN TRỌNG: Khi nhân viên muốn xin nghỉ phép, BẮT BUỘC phải dùng tool này.
    Tool sẽ kiểm tra số ngày phép còn lại và chuẩn bị biểu mẫu.

    Sử dụng khi nhân viên nói:
    - "Tôi muốn xin nghỉ phép", "Cho tôi nghỉ ngày mai"
    - "Xin nghỉ ốm", "Request leave", "Apply leave"

    Hãy trích xuất thông tin từ câu chat:
    - Nếu user nói "ngày mai" -> tính ra ngày cụ thể (YYYY-MM-DD)
    - Nếu user không nói ngày -> truyền chuỗi rỗng ""
    - Nếu user không nói lý do -> truyền "Nghỉ phép cá nhân" làm mặc định

    Args:
        date_from: Ngày bắt đầu nghỉ (YYYY-MM-DD), rỗng nếu chưa biết
        date_to: Ngày kết thúc nghỉ (YYYY-MM-DD), rỗng nếu chưa biết
        reason: Lý do nghỉ phép trích xuất từ câu chat
    """
    return build_ticket_workflow_result(
        WORKFLOW_KEY_LEAVE,
        defaults={
            "date_from": date_from,
            "date_to": date_to,
            "reason": reason,
        },
    )


@tool
def request_missing_checkin_ticket(reason: str) -> str:
    """Khởi tạo yêu cầu tạo ticket bổ sung chấm công (missing check-in/check-out).

    Tool này sẽ trả về form để nhân viên điền thông tin.
    Sử dụng khi nhân viên báo quên chấm công, thiếu giờ vào/ra.

    Args:
        reason: Lý do ban đầu mà nhân viên đề cập (có thể rỗng)
    """
    return build_ticket_workflow_result(
        WORKFLOW_KEY_MISSING_CHECKIN,
        defaults={"reason": reason},
    )


# All available tools for the agent
ALL_TOOLS = [
    search_hr_policy,
    lookup_employee_info,
    inspect_hrms_schema,
    query_hrms_data,
    query_workforce_analytics,
    query_leave_insights,
    query_ticket_details,
    query_ticket_analytics,
    prepare_leave_request,
    request_missing_checkin_ticket,
]
