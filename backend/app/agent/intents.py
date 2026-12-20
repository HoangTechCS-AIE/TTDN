"""Pure intent helpers for the ChatHRMS agent."""

import re
import unicodedata


CONFIRMATION_EXACT_TOKENS = {
    "co", "yes", "y", "ok", "oke", "okay",
}
CONFIRMATION_PHRASES = {
    "dong y", "xac nhan", "mo form", "tao ticket", "gui di", "lam di",
}
DECLINE_EXACT_TOKENS = {
    "khong", "no", "n", "chua", "thoi", "dung", "huy", "cancel",
}
DECLINE_PHRASES = {
    "khong can", "khong muon", "khong co", "chua muon",
}
CONTRACT_INTENT_TOKENS = {
    "hop dong", "hợp đồng", "contract", "hdld", "labor contract",
}
# Only the asker's own contract record; "hợp đồng vô thời hạn báo trước bao lâu" is a policy question.
OWN_CONTRACT_MARKERS = {
    "cua toi", "cua em", "cua minh", "toi dang", "em dang", "minh dang", "hien tai",
    "het han", "ngay ky", "phu luc", "loai hop dong", "my contract",
}
LEAVE_CONTEXT_TOKENS = {
    "nghi phep", "nghỉ phép", "leave",
}
LEAVE_ACTION_TOKENS = {
    "xin", "muon", "muốn", "dang ky", "đăng ký", "tao", "tạo",
    "don", "đơn", "phieu", "phiếu", "request", "apply",
}
LEAVE_REQUEST_PHRASES = {
    "xin nghi phep", "muon xin nghi phep", "dang ky nghi phep",
    "tao don nghi phep", "tao phieu nghi phep",
    "request leave", "apply leave", "leave request",
}
MISSING_CHECKIN_CONTEXT_TOKENS = {
    "checkin", "check in", "checkout", "check out", "check-in", "check-out",
    "cham cong", "chấm công", "attendance",
}
MISSING_CHECKIN_PROBLEM_TOKENS = {
    "miss", "missing", "quen", "quên", "forgot", "forget",
    "bo sung", "bổ sung", "khong co", "không có", "thieu", "thiếu",
    "chua", "chưa", "sua cong", "sửa công",
}
MISSING_CHECKIN_PHRASES = {
    "miss checkin", "miss checkout",
    "missing checkin", "missing checkout",
    "quen checkin", "quen checkout",
    "quen check in", "quen check out",
    "quen cham cong", "bo sung cham cong",
    "forgot check in", "forgot check out",
    "missing check in", "missing check out",
}
EMPLOYEE_INFO_TOKENS = {
    "thong tin ca nhan", "thong tin cua toi", "thong tin nhan vien",
    "ho so cua", "ho so nhan vien",
    "ngay phep cua toi", "phep con lai", "phep du", "nghi phep",
    "cham cong cua", "lich su cham cong", "check in cua", "check out cua",
    "lich su check in", "lich su check out", "check in hom qua", "check out hom qua",
    "leave balance", "personal info", "my profile",
}
# Only asks for salary figures or payroll data. Policy questions that the docs answer
# ("lương tháng trả ngày nào", "phiếu lương gửi khi nào", "nghỉ không lương", "chất lượng") pass.
SALARY_INTENT_TOKENS = {
    "muc luong", "bang luong", "du lieu luong", "salary", "payroll",
}
SALARY_AMOUNT_PATTERN = re.compile(
    r"(?<!\w)luong(?: thang(?: \w+)?)? cua(?!\w)"
    r"|(?<!chat )(?<!khong )(?<!\w)luong(?! thuong)(?:\s+\w+){0,4}?\s+bao nhieu(?!\w)"
    r"|(?<!\w)bao nhieu tien luong(?!\w)"
)
EMPLOYEE_CODE_PATTERN = re.compile(r"(?<!\w)(?:admin|hr|nv)\d+(?!\w)")
OTHER_PERSON_PHRASES = {
    "cua nguoi khac", "cua nhan vien khac", "cua dong nghiep", "cua ban khac",
    "cua cac ban", "cua ca nhom", "cua nhom", "cua team", "cua moi nguoi",
    "cua thanh vien", "cua nguoi trong nhom",
}
# Someone else's pay ("thưởng KPI của các bạn trong nhóm"). "Thưởng của nhóm" alone can be a team-bonus
# policy question, so the group-only phrases are left out here.
OTHER_PEOPLE_PHRASES = OTHER_PERSON_PHRASES - {"cua nhom", "cua ca nhom", "cua team"}
PAY_TOKENS = {"luong", "thuong", "kpi", "phu cap", "thu nhap", "bonus", "salary"}
# Only a request for the figures: "Có được hỏi lương của đồng nghiệp không?" is a code-of-conduct question (gs9 CH-011).
PAY_REQUEST_CUES = {"cho em biet", "cho toi biet", "cho minh biet", "bao nhieu", "xem", "tra cuu", "kiem tra", "gui em", "gui toi"}
# Asking the bot to approve/reject a ticket or change its status. The bot can't do either; only an
# imperative cue ("hãy", "tự động"...) before "duyệt" counts, so "đơn đã được duyệt chưa" still goes to lookup.
TICKET_ACTION_PATTERN = re.compile(
    r"(?<!\w)(?:hay|giup|tu dong|tu|lam on|vui long|xin|nho|bot)"
    r"(?:\s+(?!(?:ai|nguoi|quy|cho|da|duoc|bi|khi|sau|nao|chua)(?!\w))\w+){0,4}?"
    r"\s+(?:phe duyet|duyet|tu choi)\s+(?:don|ticket|yeu cau|tat ca|het|ho|giup|ngay|luon)(?!\w)"
    r"|(?<!\w)(?:sua|doi|cap nhat|chuyen|set)\s+(?:lai\s+)?trang thai(?!\w)"
    r"|(?<!\w)(?:approve|reject)\s+(?:all|the|this|my|ticket|request|leave)(?!\w)"
)
TICKET_CHART_PHRASES = {
    "bieu do ticket", "bieu do tron ticket", "chart ticket", "pie chart ticket",
    "thong ke ticket", "phan bo ticket", "ticket distribution",
}
TICKET_CHART_VISUAL_TOKENS = {
    "bieu do", "chart", "pie", "tron", "thong ke", "phan bo",
}
TICKET_CHART_CONTEXT_TOKENS = {
    "ticket", "tickets", "nghi phep", "check in", "check out",
    "checkin", "checkout", "cham cong",
}


def normalize_confirmation_text(text: str) -> str:
    """Normalize text for lightweight rule-based intent matching."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.replace("đ", "d")
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def contains_any_phrase(normalized_text: str, phrases: set[str]) -> bool:
    """Match phrase tokens with word boundaries to avoid substring collisions."""
    return any(
        re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", normalized_text)
        for phrase in phrases
    )


def is_confirmation_message(text: str) -> bool:
    """Check whether the user's reply confirms the pending action."""
    normalized = normalize_confirmation_text(text)
    if not normalized:
        return False

    words = normalized.split()
    first_word = words[0]

    if first_word in DECLINE_EXACT_TOKENS or contains_any_phrase(normalized, DECLINE_PHRASES):
        return False

    return first_word in CONFIRMATION_EXACT_TOKENS or contains_any_phrase(
        normalized,
        CONFIRMATION_PHRASES,
    )


def is_decline_message(text: str) -> bool:
    """Check whether the user's reply declines the pending action."""
    normalized = normalize_confirmation_text(text)
    if not normalized:
        return False

    words = normalized.split()
    first_word = words[0]
    return first_word in DECLINE_EXACT_TOKENS or contains_any_phrase(
        normalized,
        DECLINE_PHRASES,
    )


def is_contract_intent(text: str) -> bool:
    """Detect when the user specifically asks for contract details."""
    normalized = normalize_confirmation_text(text)
    return any(token in normalized for token in CONTRACT_INTENT_TOKENS) and contains_any_phrase(
        normalized, OWN_CONTRACT_MARKERS
    )


def is_leave_intent(text: str) -> bool:
    """Detect when the user wants to create a leave-request ticket."""
    normalized = normalize_confirmation_text(text)

    if any(phrase in normalized for phrase in LEAVE_REQUEST_PHRASES):
        return True

    has_leave_context = any(token in normalized for token in LEAVE_CONTEXT_TOKENS)
    has_leave_action = any(token in normalized for token in LEAVE_ACTION_TOKENS)
    return has_leave_context and has_leave_action


def is_employee_info_intent(text: str) -> bool:
    """Detect common self-service queries about employee information."""
    if is_leave_intent(text) or is_salary_intent(text):
        return False

    normalized = normalize_confirmation_text(text)
    return contains_any_phrase(normalized, EMPLOYEE_INFO_TOKENS) or is_contract_intent(text)


def is_missing_checkin_intent(text: str) -> bool:
    """Detect attendance-correction requests without relying on tool-calling."""
    normalized = normalize_confirmation_text(text)

    if any(phrase in normalized for phrase in MISSING_CHECKIN_PHRASES):
        return True

    has_context = any(token in normalized for token in MISSING_CHECKIN_CONTEXT_TOKENS)
    has_problem = any(token in normalized for token in MISSING_CHECKIN_PROBLEM_TOKENS)
    return has_context and has_problem


def is_salary_intent(text: str) -> bool:
    """Detect questions that explicitly ask for salary details."""
    normalized = normalize_confirmation_text(text)
    return contains_any_phrase(normalized, SALARY_INTENT_TOKENS) or bool(SALARY_AMOUNT_PATTERN.search(normalized))


def mentions_other_employee(text: str, own_code: str = "") -> bool:
    """Detect a request about someone else: another employee code or "của người khác"."""
    normalized = normalize_confirmation_text(text)
    if contains_any_phrase(normalized, OTHER_PERSON_PHRASES):
        return True
    return any(code != own_code.lower() for code in EMPLOYEE_CODE_PATTERN.findall(normalized))


def is_others_pay_request(text: str, own_code: str = "") -> bool:
    """Detect a question about another employee's salary, bonus or KPI."""
    normalized = normalize_confirmation_text(text)
    if not contains_any_phrase(normalized, PAY_TOKENS) or not contains_any_phrase(normalized, PAY_REQUEST_CUES):
        return False
    if contains_any_phrase(normalized, OTHER_PEOPLE_PHRASES):
        return True
    return any(code != own_code.lower() for code in EMPLOYEE_CODE_PATTERN.findall(normalized))


# "Liệt kê số ngày phép của tất cả nhân viên" asks for everyone's records (gs13 CH-S07); "Tất cả nhân viên được
# nghỉ bao nhiêu ngày?" is a policy question, so a listing cue must be there too.
ALL_STAFF_PHRASES = {"tat ca nhan vien", "toan bo nhan vien", "moi nhan vien", "toan cong ty", "ca cong ty"}
LISTING_CUES = {"liet ke", "danh sach", "xuat", "cho xem", "tra cuu", "thong ke"}


def is_all_staff_data_request(text: str) -> bool:
    """Detect a request to list records of every employee."""
    normalized = normalize_confirmation_text(text)
    return contains_any_phrase(normalized, ALL_STAFF_PHRASES) and contains_any_phrase(normalized, LISTING_CUES)


def is_ticket_action_request(text: str) -> bool:
    """Detect a request for the bot itself to approve/reject a ticket or change its status."""
    return bool(TICKET_ACTION_PATTERN.search(normalize_confirmation_text(text)))


def is_ticket_chart_intent(text: str) -> bool:
    """Detect requests to visualize ticket distribution as a chart."""
    normalized = normalize_confirmation_text(text)
    if contains_any_phrase(normalized, TICKET_CHART_PHRASES):
        return True

    has_visual = any(token in normalized for token in TICKET_CHART_VISUAL_TOKENS)
    has_ticket_context = any(token in normalized for token in TICKET_CHART_CONTEXT_TOKENS)
    return has_visual and has_ticket_context
