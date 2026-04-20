from datetime import datetime, timezone

from app.models.schemas import ChatSessionResponse, TicketResponse


def test_ticket_response_serializes_naive_sqlite_timestamp_as_utc():
    response = TicketResponse(
        id=1,
        employee_id=99,
        ticket_type="leave",
        status="submitted",
        payload={},
        created_at=datetime(2026, 4, 20, 7, 41, 51),
    )

    assert response.model_dump(mode="json")["created_at"] == "2026-04-20T07:41:51Z"


def test_chat_session_response_preserves_utc_offset_in_json():
    response = ChatSessionResponse(
        id="session-1",
        title="Test",
        created_at=datetime(2026, 4, 20, 7, 41, 51, tzinfo=timezone.utc),
        updated_at=datetime(2026, 4, 20, 8, 0, 0, tzinfo=timezone.utc),
    )

    payload = response.model_dump(mode="json")

    assert payload["created_at"] == "2026-04-20T07:41:51Z"
    assert payload["updated_at"] == "2026-04-20T08:00:00Z"
