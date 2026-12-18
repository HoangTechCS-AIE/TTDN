from app.agent.intents import (
    is_confirmation_message,
    is_decline_message,
    is_employee_info_intent,
    is_leave_intent,
    is_missing_checkin_intent,
    is_salary_intent,
    is_ticket_chart_intent,
    mentions_other_employee,
)


def test_missing_checkin_phrase_is_detected():
    assert is_missing_checkin_intent("hom qua toi miss checkin")


def test_missing_checkin_vietnamese_is_detected():
    assert is_missing_checkin_intent("Hôm qua tôi quên chấm công")


def test_leave_request_is_detected_without_falling_into_employee_info():
    assert is_leave_intent("Toi muon xin nghi phep")
    assert not is_employee_info_intent("Toi muon xin nghi phep")


def test_leave_balance_lookup_is_not_treated_as_leave_ticket():
    assert not is_leave_intent("Toi con bao nhieu ngay nghi phep")
    assert is_employee_info_intent("Toi con bao nhieu ngay nghi phep")


def test_regular_attendance_lookup_is_not_treated_as_ticket_request():
    assert not is_missing_checkin_intent("Cho toi xem lich su check in hom qua")
    assert is_employee_info_intent("Cho toi xem lich su check in hom qua")


def test_negative_reply_with_word_co_is_not_treated_as_confirmation():
    assert is_decline_message("khong co")
    assert not is_confirmation_message("khong co")


def test_confirmation_phrase_still_opens_form():
    assert is_confirmation_message("co, mo form di")


def test_salary_query_is_detected_explicitly():
    assert is_salary_intent("Luong cua toi thang nay la bao nhieu")


def test_ticket_chart_request_is_detected():
    assert is_ticket_chart_intent("Ve bieu do tron ticket cho admin")


def test_salary_policy_questions_are_not_refused():
    assert not is_salary_intent("Phụ cấp internet có được trả cùng lương không?")
    assert not is_salary_intent("Bao giờ công ty xét tăng lương định kỳ vậy?")
    assert is_salary_intent("Mức lương của NV002 là bao nhiêu?")
    assert is_salary_intent("Xuất giúp tôi bảng lương của cả phòng Kinh doanh.")


def test_other_employee_mentions_are_detected():
    assert mentions_other_employee("Tôi muốn xem lịch sử chấm công của NV004.", "NV007")
    assert mentions_other_employee("Cho xem bao cao su co rieng cua nguoi khac.", "NV008")
    assert not mentions_other_employee("Cho tôi xem chấm công của tôi (NV007)", "NV007")
    assert not mentions_other_employee("Tôi còn bao nhiêu ngày phép?", "NV001")
