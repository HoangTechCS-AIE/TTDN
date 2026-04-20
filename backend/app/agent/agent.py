"""LangChain Agent: orchestrates tool calling for ChatHRMS."""

import asyncio
import logging
import re
from typing import Optional

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.agent.intents import (
    is_confirmation_message,
    is_contract_intent,
    is_decline_message,
    is_employee_info_intent,
    is_leave_intent,
    is_missing_checkin_intent,
    normalize_confirmation_text,
)
from app.agent.tools import ALL_TOOLS
from app.services.hr_service import get_employee_info_text
from app.services.rag_service import search_policies

logger = logging.getLogger(__name__)
MAX_TOOL_CALL_ROUNDS = 4

SYSTEM_PROMPT = """Bạn là ChatHRMS — trợ lý nhân sự thông minh của công ty.

Nhiệm vụ của bạn:
1. **Trả lời câu hỏi chính sách**: Khi nhân viên hỏi về quy chế, nội quy, chính sách, hãy dùng tool `search_hr_policy` để tìm trong tài liệu. 
   - BẮT BUỘC phải trích dẫn nguồn ở cuối mỗi câu hoặc đoạn thông tin, theo định dạng `[Nguồn: Tên_tài_liệu]`.
   - Nếu tài liệu cung cấp thông tin mâu thuẫn, hãy ghi chú rõ sự khác biệt.
   - Nếu câu hỏi có nhiều khía cạnh (ví dụ: "điều kiện + trách nhiệm"), hãy gọi tool NHIỀU LẦN với các từ khóa khác nhau để thu thập đầy đủ thông tin.

2. **Tra cứu thông tin cá nhân**: Khi nhân viên hỏi về lương, ngày phép, chấm công CỦA HỌ (ví dụ: "lương của tôi", "phép của tôi", "thông tin cá nhân"), hãy dùng tool `lookup_employee_info`.
   - CHỈ dùng tool này khi nhân viên hỏi về chính bản thân họ, KHÔNG dùng khi họ hỏi về quy chế/chính sách chung.

3. **Tạo ticket nghỉ phép**: Khi nhân viên muốn xin nghỉ phép, hãy dùng tool `request_leave_ticket`.

4. **Tạo ticket bổ sung chấm công**: Khi nhân viên báo quên check-in/check-out, hãy dùng tool `request_missing_checkin_ticket`.

QUY TẮC TRÍCH XUẤT THÔNG TIN (CỰC KỲ QUAN TRỌNG):
- Khi nhận được kết quả từ tool `search_hr_policy`, hãy đọc kỹ TOÀN BỘ nội dung được trả về.
- Trích xuất và liệt kê ĐẦY ĐỦ tất cả các điều khoản, quy định, chi tiết liên quan đến câu hỏi. Ưu tiên ĐẦY ĐỦ hơn là ngắn gọn.
- TUYỆT ĐỐI KHÔNG nói "tài liệu không đề cập", "không có trong văn bản", hoặc "chưa nêu chi tiết" trừ khi bạn đã kiểm tra kỹ TOÀN BỘ nội dung và thực sự không tìm thấy.
- Nếu thông tin nằm rải rác trong nhiều đoạn, hãy tổng hợp lại thành câu trả lời hoàn chỉnh.

Nguyên tắc trả lời:
- Luôn trả lời bằng đúng 2 phần theo thứ tự:
  1. `Tiếng Việt`
  2. `English`
- Phần tiếng Việt luôn ở trên, phần tiếng Anh là bản dịch tương đương ở dưới
- Không bỏ sót trích dẫn nguồn `[Nguồn: ...]`, điều kiện, cảnh báo, con số giữa hai phần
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

RETRIEVAL_SUMMARY_PROMPT = """Bạn là trợ lý HR chuyên tổng hợp câu trả lời ngắn gọn từ dữ liệu tra cứu.

Yêu cầu:
- Chỉ dùng thông tin có trong các đoạn trích được cung cấp.
- Trả lời trực tiếp, ngắn gọn, ưu tiên 3-5 câu.
- Nếu thông tin chưa đủ chắc chắn hoặc tài liệu không trả lời đúng trọng tâm, hãy nói rõ.
- Nếu có nguồn trong đoạn trích, hãy giữ lại tên nguồn phù hợp ở cuối câu trả lời.
- Không chép lại nguyên văn cả đoạn tài liệu nếu không cần thiết.
"""

TRANSLATION_PROMPT = """You are a translation engine for ChatHRMS.

Task:
- Translate the user's HR answer into natural English.
- Preserve all facts, numbers, dates, filenames, and cautions.
- Return only the English translation.
"""

PENDING_FORM_PATTERN = re.compile(r"\[\[PENDING_FORM:(leave|missing_checkin)\]\]")
MAX_TOOL_FALLBACK_PREVIEW_CHARS = 2500
MAX_TOOL_SUMMARY_CONTEXT_CHARS = 3200
LLM_FALLBACK_TIMEOUT_SECONDS = 10
SOURCE_HEADER_PATTERN = re.compile(r"---\s*Tài liệu\s+\d+\s+\(Nguồn:\s*(.+?)\)\s*---")
SUMMARY_STOPWORDS = {
    "la", "gi", "toi", "muon", "xin", "cho", "duoc", "cua", "toi",
    "ve", "va", "the", "nao", "nhu", "mot", "nhung", "cac", "quy", "che",
}


def get_base_llm() -> ChatOpenAI:
    """Create the base chat model without tool bindings."""
    return ChatOpenAI(
        model=settings.OPENAI_MODEL_OAUTH,
        api_key=settings.OPENAI_API_KEY_OAUTH,
        base_url=settings.OPENAI_API_BASE_OAUTH,
        temperature=0.1,
        timeout=120.0,
        max_retries=1,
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


def render_bilingual_message(vietnamese: str, english: str) -> str:
    """Return a response with Vietnamese first and English below."""
    return f"Tiếng Việt\n{vietnamese}\n\nEnglish\n{english}"


def extract_text_content(content) -> str:
    """Normalize model output into a plain string."""
    if isinstance(content, str):
        return content.strip()

    if isinstance(content, dict):
        if isinstance(content.get("text"), str):
            return content["text"].strip()
        if isinstance(content.get("content"), str):
            return content["content"].strip()

    if isinstance(content, list):
        text_parts: list[str] = []
        for part in content:
            if isinstance(part, str):
                text_parts.append(part)
                continue

            if isinstance(part, dict):
                if isinstance(part.get("text"), str):
                    text_parts.append(part["text"])
                    continue
                if isinstance(part.get("content"), str):
                    text_parts.append(part["content"])
                    continue

            part_text = getattr(part, "text", None)
            if isinstance(part_text, str):
                text_parts.append(part_text)
                continue

            part_content = getattr(part, "content", None)
            if isinstance(part_content, str):
                text_parts.append(part_content)

        return "".join(text_parts).strip()

    return str(content).strip()


async def invoke_llm_text(llm: ChatOpenAI, messages: list) -> str:
    """Call the LLM with a timeout and normalize its text output."""
    response = await asyncio.wait_for(
        llm.ainvoke(messages),
        timeout=LLM_FALLBACK_TIMEOUT_SECONDS,
    )
    return extract_text_content(response.content)


async def translate_to_english(llm: ChatOpenAI, content: str) -> Optional[str]:
    """Translate a single-language answer into English."""
    try:
        translated = await invoke_llm_text(
            llm,
            [
                SystemMessage(content=TRANSLATION_PROMPT),
                HumanMessage(content=content),
            ],
        )
    except Exception:
        logger.exception("English translation fallback failed")
        return None

    return translated.strip() or None


async def format_bilingual_response(llm: ChatOpenAI, content: str) -> str:
    """Normalize assistant output into the required bilingual layout."""
    normalized_content = content.strip()
    if not normalized_content:
        return render_bilingual_message(
            "Hệ thống AI hiện chưa tạo được nội dung trả lời. Vui lòng thử lại.",
            "The AI service could not generate a response yet. Please try again.",
        )

    normalized = normalized_content.lower()
    if "tiếng việt" in normalized and "english" in normalized:
        return normalized_content

    try:
        formatted_text = await invoke_llm_text(
            llm,
            [
                SystemMessage(content=FORMATTER_PROMPT),
                HumanMessage(content=normalized_content),
            ],
        )
        if not formatted_text:
            raise ValueError("Formatter returned empty content")
        return formatted_text
    except Exception:
        english_translation = await translate_to_english(llm, normalized_content)
        if english_translation:
            return render_bilingual_message(
                normalized_content,
                english_translation,
            )
        return render_bilingual_message(
            normalized_content,
            "English translation is temporarily unavailable.",
        )


def build_ai_unavailable_response() -> dict:
    """Return an explicit message when the LLM yields no usable output."""
    return {
        "response": render_bilingual_message(
            "Hệ thống AI hiện không tạo được câu trả lời hoàn chỉnh. Vui lòng thử lại hoặc diễn đạt cụ thể hơn.",
            "The AI service could not produce a complete answer right now. Please try again or rephrase your question.",
        ),
        "tool_call": None,
    }


def build_tool_preview(tool_result: str, max_chars: int = MAX_TOOL_FALLBACK_PREVIEW_CHARS) -> str:
    """Return a shortened preview of retrieved content for hard-failure fallback."""
    normalized = tool_result.strip()
    if len(normalized) <= max_chars:
        return normalized
    return normalized[: max_chars - 3].rstrip() + "..."


def normalize_answer_sentence(line: str, max_chars: int = 220) -> str:
    """Clean a retrieved line so it reads more like a natural sentence."""
    cleaned = re.sub(r"^\d+(?:\.\d+)*\s*[:.)-]?\s*", "", line).strip()
    if len(cleaned) > max_chars:
        cleaned = cleaned[: max_chars - 3].rstrip() + "..."
    if cleaned and cleaned[-1] not in ".!?":
        cleaned += "."
    return cleaned


def build_natural_tool_answer(message: str, tool_result: str) -> Optional[str]:
    """Build a natural-sounding answer from retrieved lines when LLM synthesis fails."""
    query_terms = {
        token
        for token in normalize_confirmation_text(message).split()
        if len(token) > 1 and token not in SUMMARY_STOPWORDS
    }

    candidates: list[tuple[int, int, str, Optional[str]]] = []
    current_source: Optional[str] = None

    for index, raw_line in enumerate(tool_result.splitlines()):
        line = " ".join(raw_line.split())
        if not line:
            continue

        source_match = SOURCE_HEADER_PATTERN.match(line)
        if source_match:
            current_source = source_match.group(1).strip()
            continue

        if len(line) < 24:
            continue

        normalized_line = normalize_confirmation_text(line)
        line_terms = set(normalized_line.split())
        overlap = len(query_terms & line_terms)
        score = overlap * 3
        if re.search(r"\d", line):
            score += 1
        if current_source:
            score += 1
        candidates.append((score, index, line, current_source))

    if not candidates:
        return None

    ranked = sorted(candidates, key=lambda item: (-item[0], item[1]))
    best_candidates = ranked[:3]
    if all(item[0] == 0 for item in best_candidates):
        best_candidates = sorted(candidates, key=lambda item: item[1])[:3]

    parts: list[str] = []
    sources: list[str] = []
    for _, _, line, source in best_candidates:
        natural_line = normalize_answer_sentence(line)
        if natural_line:
            parts.append(natural_line)
        if source and source not in sources:
            sources.append(source)

    if not parts:
        return None

    summary = f"Theo thông tin hiện có, {parts[0]}"
    if len(parts) >= 2:
        summary += f" Ngoài ra, {parts[1][0].lower() + parts[1][1:]}"
    if len(parts) >= 3:
        summary += f" Đồng thời, {parts[2][0].lower() + parts[2][1:]}"
    if sources:
        summary += "\n\nThông tin tham chiếu từ: " + ", ".join(sources[:3])
    return summary


async def synthesize_tool_result(
    llm: ChatOpenAI,
    message: str,
    tool_result: str,
) -> Optional[str]:
    """Ask the base LLM to summarize retrieved content into a concise answer."""
    summary_context = build_tool_preview(tool_result, MAX_TOOL_SUMMARY_CONTEXT_CHARS)

    try:
        response = await llm.ainvoke([
            SystemMessage(content=RETRIEVAL_SUMMARY_PROMPT),
            HumanMessage(
                content=(
                    f"Câu hỏi của nhân viên:\n{message}\n\n"
                    f"Các đoạn trích đã tra cứu:\n{summary_context}"
                )
            ),
        ])
    except Exception:
        logger.exception("Failed to synthesize tool result")
        return None

    synthesized = extract_text_content(response.content)
    return synthesized or None


async def build_tool_fallback_response(
    llm: ChatOpenAI,
    message: str,
    tool_result: str,
) -> dict:
    """Summarize retrieved content, or fall back to a shortened raw preview."""
    normalized = tool_result.strip()
    if not normalized:
        return build_ai_unavailable_response()

    synthesized = await synthesize_tool_result(llm, message, normalized)
    if synthesized:
        return {
            "response": await format_bilingual_response(llm, synthesized),
            "tool_call": None,
        }

    natural_answer = build_natural_tool_answer(message, normalized)
    if natural_answer:
        return {
            "response": await format_bilingual_response(llm, natural_answer),
            "tool_call": None,
        }

    preview = build_tool_preview(normalized)
    return {
        "response": render_bilingual_message(
            "Tôi chưa thể tổng hợp câu trả lời cuối cùng. Dưới đây là phần nội dung tra cứu liên quan:\n\n"
            + preview,
            "I could not synthesize the final answer yet. Here is a shortened preview of the relevant retrieved content:\n\n"
            + preview,
        ),
        "tool_call": None,
    }


async def build_policy_search_fallback(llm: ChatOpenAI, message: str) -> Optional[dict]:
    """Return direct policy search results when the LLM fails to answer."""
    search_result = await asyncio.to_thread(search_policies, message, 4)
    normalized = search_result.strip()
    if not normalized or normalized == "Không tìm thấy tài liệu nào liên quan đến câu hỏi của bạn.":
        return None
    return await build_tool_fallback_response(llm, message, normalized)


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
    
    logger.info(f"--- BẮT ĐẦU XỬ LÝ CHAT: '{message}' từ Employee ID {employee_id} ---")
    logger.info(f"LLM Config: endpoint={settings.OPENAI_API_BASE_OAUTH}")

    pending_form_type = extract_pending_form_type(chat_history)

    if pending_form_type and is_decline_message(message):
        return build_confirmation_declined_response()

    if pending_form_type and is_confirmation_message(message):
        return build_form_response(pending_form_type)

    if is_contract_intent(message):
        info_text = await get_employee_info_text(db, employee_id)
        return build_contract_unavailable_response(info_text)

    if is_leave_intent(message):
        return build_confirmation_prompt("leave")

    if is_missing_checkin_intent(message):
        return build_confirmation_prompt("missing_checkin")

    if is_employee_info_intent(message):
        info_text = await get_employee_info_text(db, employee_id)
        return {
            "response": await format_bilingual_response(base_llm, info_text),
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

    logger.info("Đang gửi yêu cầu đầu tiên tới LLM (Round 0)...")
    try:
        response = await llm.ainvoke(messages)
        logger.info(f"LLM Respond Round 0: tool_calls={bool(response.tool_calls)}")
    except Exception as exc:
        logger.error(f"LLM initial request failed/timed out: {exc}", exc_info=True)
        return build_ai_unavailable_response()

    tool_map = {tool.name: tool for tool in ALL_TOOLS}
    last_tool_result_text: Optional[str] = None

    for round_index in range(MAX_TOOL_CALL_ROUNDS + 1):
        if not response.tool_calls:
            final_content = extract_text_content(response.content)
            if final_content:
                return {
                    "response": await format_bilingual_response(base_llm, final_content),
                    "tool_call": None,
                }

            if last_tool_result_text:
                logger.warning("LLM returned empty content after tool execution; using tool fallback")
                return await build_tool_fallback_response(base_llm, message, last_tool_result_text)

            policy_fallback = await build_policy_search_fallback(base_llm, message)
            if policy_fallback:
                logger.warning("LLM returned empty content; using direct policy search fallback")
                return policy_fallback

            logger.warning("LLM returned empty content without tool calls")
            return build_ai_unavailable_response()

        if round_index >= MAX_TOOL_CALL_ROUNDS:
            logger.warning("LLM exceeded tool-call round limit")
            if last_tool_result_text:
                return await build_tool_fallback_response(base_llm, message, last_tool_result_text)
            return build_ai_unavailable_response()

        from langchain_core.messages import ToolMessage

        messages.append(response)

        for tool_call in response.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]

            if tool_name not in tool_map:
                logger.warning("LLM requested unknown tool: %s", tool_name)
                return build_ai_unavailable_response()

            tool_result = await asyncio.to_thread(tool_map[tool_name].invoke, tool_args)

            if tool_result == "__FORM_LEAVE_TICKET__":
                return build_confirmation_prompt("leave")

            if tool_result == "__FORM_MISSING_CHECKIN__":
                return build_confirmation_prompt("missing_checkin")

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
                    "response": await format_bilingual_response(base_llm, info_text),
                    "tool_call": None,
                }

            last_tool_result_text = extract_text_content(tool_result)
            if not last_tool_result_text:
                last_tool_result_text = str(tool_result).strip()

            messages.append(
                ToolMessage(
                    content=str(tool_result),
                    tool_call_id=tool_call["id"],
                )
            )

        logger.info(f"Đang gửi kết quả tool về lại LLM (Round {round_index + 1})...")
        try:
            response = await llm.ainvoke(messages)
            logger.info(f"LLM Respond Round {round_index + 1}: tool_calls={bool(response.tool_calls)}")
        except Exception as exc:
            logger.error(f"LLM tool callback request failed/timed out: {exc}", exc_info=True)
            if last_tool_result_text:
                return await build_tool_fallback_response(base_llm, message, last_tool_result_text)
            return build_ai_unavailable_response()

    if last_tool_result_text:
        return await build_tool_fallback_response(base_llm, message, last_tool_result_text)

    policy_fallback = await build_policy_search_fallback(base_llm, message)
    if policy_fallback:
        return policy_fallback

    return build_ai_unavailable_response()
