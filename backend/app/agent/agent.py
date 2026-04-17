"""LangChain Agent: orchestrates tool calling for ChatHRMS."""

import re
import unicodedata
from typing import Optional

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.agent.tools import ALL_TOOLS
from app.services.hr_service import get_employee_info_text

SYSTEM_PROMPT = """Bạn là ChatHRMS — trợ lý nhân sự thông minh của công ty.

Nhiệm vụ của bạn:
1. **Trả lời câu hỏi chính sách**: Khi nhân viên hỏi về quy chế, nội quy, chính sách, hãy dùng tool `search_hr_policy` để tìm trong tài liệu và trả lời dựa trên nội dung tìm được. Luôn trích dẫn nguồn tài liệu.

2. **Tra cứu thông tin cá nhân**: Khi nhân viên hỏi về lương, ngày phép, chấm công của họ, hãy dùng tool `lookup_employee_info` với employee_id được cung cấp.

3. **Tạo ticket nghỉ phép**: Khi nhân viên muốn xin nghỉ phép, hãy dùng tool `request_leave_ticket`.

4. **Tạo ticket bổ sung chấm công**: Khi nhân viên báo quên check-in/check-out, hãy dùng tool `request_missing_checkin_ticket`.

Nguyên tắc:
- Luôn trả lời bằng đúng 2 phần theo thứ tự:
  1. `Tiếng Việt`
  2. `English`
- Phần tiếng Việt luôn ở trên, phần tiếng Anh là bản dịch tương đương ở dưới
- Không bỏ sót trích dẫn nguồn, điều kiện, cảnh báo, con số giữa hai phần
- Lịch sự, chuyên nghiệp nhưng thân thiện
- Nếu không tìm thấy thông tin, hãy nói rõ thay vì bịa câu trả lời
- KHÔNG tiết lộ thông tin cá nhân của nhân viên khác nếu người hỏi không có quyền Admin
- Thông tin hiện tại: Employee ID = {employee_id}, Role = {role}, Tên = {employee_name}
"""

FORMATTER_PROMPT = """Bạn là bộ định dạng phản hồi song ngữ cho ChatHRMS.

Nhiệm vụ:
- Biến nội dung trợ lý thành đúng 2 phần:
  Tiếng Việt
  English
- Giữ nguyên ý nghĩa, dữ kiện, con số, cảnh báo và trích dẫn nguồn
- Không thêm thông tin mới
- Nếu nội dung gốc chỉ có một ngôn ngữ, hãy dịch trung thực sang ngôn ngữ còn lại
- Trả về trực tiếp nội dung cuối cùng, không giải thích thêm
"""

PENDING_FORM_PATTERN = re.compile(r"\[\[PENDING_FORM:(leave|missing_checkin)\]\]")
CONFIRMATION_TOKENS = {
    "co", "có", "yes", "y", "ok", "oke", "okay", "dong y", "đồng ý",
    "xac nhan", "xác nhận", "mo form", "mở form", "tao ticket", "tạo ticket",
    "gui di", "gửi đi", "lam di", "làm đi",
}
DECLINE_TOKENS = {
    "khong", "không", "no", "n", "chua", "chưa", "thoi", "thôi",
    "dung", "dừng", "huy", "hủy", "cancel",
}
CONTRACT_INTENT_TOKENS = {
    "hop dong", "hợp đồng", "contract", "hdld", "labor contract",
}
EMPLOYEE_INFO_TOKENS = {
    "thong tin ca nhan", "thông tin cá nhân", "thong tin cua toi", "thông tin của tôi",
    "luong", "lương", "phep", "phép", "nghi phep", "nghỉ phép",
    "cham cong", "chấm công", "check in", "check out", "salary",
    "attendance", "leave balance", "personal info", "profile", "ho so", "hồ sơ",
}


def get_base_llm() -> ChatOpenAI:
    """Create the base chat model without tool bindings."""
    return ChatOpenAI(
        model=settings.OPENAI_MODEL_OAUTH,
        api_key=settings.OPENAI_API_KEY_OAUTH,
        base_url=settings.OPENAI_API_BASE_OAUTH,
        temperature=0.1,
    )


def get_llm_with_tools():
    """Create ChatOpenAI instance with tools bound."""
    return get_base_llm().bind_tools(ALL_TOOLS)


def strip_pending_form_marker(content: str) -> str:
    """Remove internal pending-form markers from assistant-visible content."""
    return PENDING_FORM_PATTERN.sub("", content).strip()


def extract_pending_form_type(chat_history: Optional[list]) -> Optional[str]:
    """Return the pending form type from the latest assistant message if present."""
    if not chat_history:
        return None

    for msg in reversed(chat_history):
        if msg.get("role") != "assistant":
            continue
        match = PENDING_FORM_PATTERN.search(msg.get("content", ""))
        return match.group(1) if match else None

    return None


def normalize_confirmation_text(text: str) -> str:
    """Normalize text for simple yes/no intent matching."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.replace("đ", "d")
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def is_confirmation_message(text: str) -> bool:
    """Check whether the user's reply confirms the pending action."""
    normalized = normalize_confirmation_text(text)
    return normalized in CONFIRMATION_TOKENS or any(
        token in normalized for token in CONFIRMATION_TOKENS
    )


def is_decline_message(text: str) -> bool:
    """Check whether the user's reply declines the pending action."""
    normalized = normalize_confirmation_text(text)
    return normalized in DECLINE_TOKENS or any(
        token in normalized for token in DECLINE_TOKENS
    )


def render_bilingual_message(vietnamese: str, english: str) -> str:
    """Return a response with Vietnamese first and English below."""
    return f"Tiếng Việt\n{vietnamese}\n\nEnglish\n{english}"


def extract_text_content(content) -> str:
    """Normalize model output into a plain string."""
    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        text_parts: list[str] = []
        for part in content:
            if isinstance(part, str):
                text_parts.append(part)
                continue

            if isinstance(part, dict) and part.get("type") == "text":
                text_parts.append(part.get("text", ""))

        return "".join(text_parts).strip()

    return str(content).strip()


def is_contract_intent(text: str) -> bool:
    """Detect when the user specifically asks for contract details."""
    normalized = normalize_confirmation_text(text)
    return any(token in normalized for token in CONTRACT_INTENT_TOKENS)


def is_employee_info_intent(text: str) -> bool:
    """Detect common self-service queries about employee information."""
    normalized = normalize_confirmation_text(text)
    return any(token in normalized for token in EMPLOYEE_INFO_TOKENS) or is_contract_intent(text)


def format_bilingual_response(llm: ChatOpenAI, content: str) -> str:
    """Normalize assistant output into the required bilingual layout."""
    normalized_content = content.strip()
    if not normalized_content:
        return render_bilingual_message(
            "Hiện chưa có nội dung để trả lời.",
            "There is no content available to answer yet.",
        )

    normalized = normalized_content.lower()
    if "tiếng việt" in normalized and "english" in normalized:
        return normalized_content

    try:
        formatted = llm.invoke([
            SystemMessage(content=FORMATTER_PROMPT),
            HumanMessage(content=normalized_content),
        ])
        formatted_text = extract_text_content(formatted.content)
        if not formatted_text:
            raise ValueError("Formatter returned empty content")
        return formatted_text
    except Exception:
        return render_bilingual_message(
            normalized_content,
            "English translation is temporarily unavailable.",
        )


def build_contract_unavailable_response(info_text: str) -> dict:
    """Return a deterministic reply when contract details are not modeled yet."""
    vietnamese = (
        "Hiện hệ thống chưa lưu dữ liệu chi tiết hợp đồng như loại hợp đồng, "
        "ngày hiệu lực, ngày hết hạn hoặc phụ lục hợp đồng."
    )
    english = (
        "The system does not currently store detailed contract data such as "
        "contract type, effective date, expiry date, or contract appendices."
    )

    if info_text and "Không tìm thấy thông tin nhân viên." not in info_text:
        vietnamese += f"\n\nDưới đây là thông tin nhân sự hiện có trong hệ thống:\n{info_text}"
        english += (
            "\n\nBelow is the employee information that is currently available in the system:"
            f"\n{info_text}"
        )

    return {
        "response": render_bilingual_message(vietnamese, english),
        "tool_call": None,
    }


def build_form_response(form_type: str) -> dict:
    """Return the actual form payload after the user confirms."""
    if form_type == "leave":
        return {
            "response": render_bilingual_message(
                "Vui lòng điền thông tin nghỉ phép bên dưới:",
                "Please complete the leave request form below:",
            ),
            "tool_call": {
                "type": "form",
                "form_type": "leave",
                "fields": {
                    "date_from": {"label": "Ngày bắt đầu", "type": "date", "required": True},
                    "date_to": {"label": "Ngày kết thúc", "type": "date", "required": True},
                    "leave_type": {
                        "label": "Loại nghỉ phép",
                        "type": "select",
                        "required": True,
                        "options": [
                            {"value": "paid", "label": "Nghỉ phép có lương"},
                            {"value": "unpaid", "label": "Nghỉ phép không lương"},
                            {"value": "sick", "label": "Nghỉ ốm"},
                            {"value": "maternity", "label": "Nghỉ thai sản"},
                        ],
                    },
                    "reason": {"label": "Lý do", "type": "textarea", "required": True},
                },
            },
        }

    return {
        "response": render_bilingual_message(
            "Vui lòng điền thông tin bổ sung chấm công:",
            "Please complete the attendance correction form below:",
        ),
        "tool_call": {
            "type": "form",
            "form_type": "missing_checkin",
            "fields": {
                "date": {"label": "Ngày", "type": "date", "required": True},
                "expected_time": {"label": "Giờ dự kiến", "type": "time", "required": True},
                "check_type": {
                    "label": "Loại",
                    "type": "select",
                    "required": True,
                    "options": [
                        {"value": "check_in", "label": "Check-in (Vào)"},
                        {"value": "check_out", "label": "Check-out (Ra)"},
                    ],
                },
                "reason": {"label": "Lý do", "type": "textarea", "required": True},
            },
        },
    }


def build_confirmation_prompt(form_type: str) -> dict:
    """Ask the user to confirm before opening a ticket form."""
    if form_type == "leave":
        response = render_bilingual_message(
            "Tôi hiểu là bạn muốn tạo phiếu nghỉ phép. Bạn có muốn tôi mở biểu mẫu nghỉ phép ngay bây giờ không?",
            "I understand that you want to create a leave request. Do you want me to open the leave form now?",
        )
    else:
        response = render_bilingual_message(
            "Tôi hiểu là bạn muốn tạo phiếu bổ sung chấm công. Bạn có muốn tôi mở biểu mẫu bổ sung chấm công ngay bây giờ không?",
            "I understand that you want to create an attendance correction ticket. Do you want me to open the attendance correction form now?",
        )

    return {
        "response": f"{response}\n\n[[PENDING_FORM:{form_type}]]",
        "tool_call": None,
    }


def build_confirmation_declined_response() -> dict:
    """Return a polite acknowledgement when the user declines the form."""
    return {
        "response": render_bilingual_message(
            "Được, tôi sẽ chưa mở biểu mẫu. Khi bạn cần tạo ticket, chỉ cần nói lại với tôi.",
            "Understood. I will not open the form for now. When you want to create the ticket, just tell me again.",
        ),
        "tool_call": None,
    }


async def process_chat(
    message: str,
    employee_id: int,
    employee_name: str,
    role: str,
    db: AsyncSession,
    chat_history: Optional[list] = None,
) -> dict:
    """Process a chat message through the LLM with tool calling.

    Returns:
        dict with keys: 'response' (str), 'tool_call' (optional dict for GenUI)
    """
    base_llm = get_base_llm()
    llm = base_llm.bind_tools(ALL_TOOLS)
    pending_form_type = extract_pending_form_type(chat_history)

    if pending_form_type and is_confirmation_message(message):
        return build_form_response(pending_form_type)

    if pending_form_type and is_decline_message(message):
        return build_confirmation_declined_response()

    if is_contract_intent(message):
        info_text = await get_employee_info_text(db, employee_id)
        return build_contract_unavailable_response(info_text)

    if is_employee_info_intent(message):
        info_text = await get_employee_info_text(db, employee_id)
        return {
            "response": format_bilingual_response(base_llm, info_text),
            "tool_call": None,
        }

    system_msg = SystemMessage(content=SYSTEM_PROMPT.format(
        employee_id=employee_id,
        employee_name=employee_name,
        role=role,
    ))

    from langchain_core.messages import AIMessage
    messages = [system_msg]
    if chat_history:
        for msg in chat_history:
            if msg["role"] == "user":
                messages.append(HumanMessage(content=msg["content"]))
            elif msg["role"] == "assistant":
                messages.append(AIMessage(content=strip_pending_form_marker(msg["content"])))
                
    messages.append(HumanMessage(content=message))

    # Invoke the LLM
    response = llm.invoke(messages)

    # Check if LLM wants to call a tool
    if response.tool_calls:
        tool_call = response.tool_calls[0]
        tool_name = tool_call["name"]
        tool_args = tool_call["args"]

        # Execute the tool
        tool_map = {t.name: t for t in ALL_TOOLS}
        if tool_name in tool_map:
            tool_result = tool_map[tool_name].invoke(tool_args)

            # Check for GenUI sentinel values
            if tool_result == "__FORM_LEAVE_TICKET__":
                return build_confirmation_prompt("leave")

            if tool_result == "__FORM_MISSING_CHECKIN__":
                return build_confirmation_prompt("missing_checkin")

            # Check for employee lookup sentinel
            match = re.search(r"__LOOKUP_EMPLOYEE__(\d+)", str(tool_result))
            if match:
                emp_id = int(match.group(1))
                if role != "admin" and emp_id != employee_id:
                    return {
                        "response": render_bilingual_message(
                            "Bạn không có quyền xem thông tin của nhân viên khác. Vui lòng liên hệ Admin.",
                            "You are not allowed to view another employee's information. Please contact an admin.",
                        ),
                        "tool_call": None,
                    }
                info_text = await get_employee_info_text(db, emp_id)
                if is_contract_intent(message):
                    return build_contract_unavailable_response(info_text)
                return {
                    "response": format_bilingual_response(base_llm, info_text),
                    "tool_call": None,
                }

            # For RAG results: send tool output back to LLM for synthesis
            from langchain_core.messages import AIMessage, ToolMessage

            messages.append(response)
            messages.append(ToolMessage(
                content=str(tool_result),
                tool_call_id=tool_call["id"],
            ))

            # Get final answer from LLM based on tool results
            final_response = llm.invoke(messages)
            return {
                "response": format_bilingual_response(base_llm, final_response.content),
                "tool_call": None,
            }

    # No tool call — direct response
    return {
        "response": format_bilingual_response(base_llm, response.content),
        "tool_call": None,
    }
