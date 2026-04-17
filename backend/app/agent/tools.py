"""LangChain Tools for the ChatHRMS Agent.

These tools are called by the LLM via Function Calling to:
1. Search HR policies (RAG)
2. Query employee personal info (DB)
3. Trigger ticket creation form (GenUI)
"""

from langchain_core.tools import tool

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

    Args:
        query: Câu hỏi hoặc từ khóa cần tra cứu
    """
    return search_policies(query, k=4)


@tool
def lookup_employee_info(employee_id: int) -> str:
    """Tra cứu thông tin cá nhân của nhân viên từ hệ thống HR.

    Thông tin bao gồm: họ tên, phòng ban, chức vụ, cấp bậc, lương,
    số ngày phép còn lại, lịch sử chấm công gần đây.

    Sử dụng tool này khi nhân viên hỏi về:
    - Thông tin cá nhân (lương, cấp bậc, phòng ban)
    - Số ngày nghỉ phép còn lại
    - Giờ check-in / check-out gần đây

    Args:
        employee_id: ID của nhân viên cần tra cứu
    """
    return f"__LOOKUP_EMPLOYEE__{employee_id}"


@tool
def request_leave_ticket(reason: str) -> str:
    """Khởi tạo yêu cầu tạo ticket nghỉ phép cho nhân viên.

    Tool này sẽ trả về form để nhân viên điền thông tin chi tiết.
    Sử dụng khi nhân viên muốn xin nghỉ phép, đăng ký ngày nghỉ.

    Args:
        reason: Lý do ban đầu mà nhân viên đề cập (có thể rỗng)
    """
    return "__FORM_LEAVE_TICKET__"


@tool
def request_missing_checkin_ticket(reason: str) -> str:
    """Khởi tạo yêu cầu tạo ticket bổ sung chấm công (missing check-in/check-out).

    Tool này sẽ trả về form để nhân viên điền thông tin.
    Sử dụng khi nhân viên báo quên chấm công, thiếu giờ vào/ra.

    Args:
        reason: Lý do ban đầu mà nhân viên đề cập (có thể rỗng)
    """
    return "__FORM_MISSING_CHECKIN__"


# All available tools for the agent
ALL_TOOLS = [
    search_hr_policy,
    lookup_employee_info,
    request_leave_ticket,
    request_missing_checkin_ticket,
]
