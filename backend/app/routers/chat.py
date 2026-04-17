"""Chat router: main chat endpoint, streaming endpoint, and history management."""

import json
import os
import re
import shutil
import tempfile
import uuid
from typing import AsyncIterator, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.agent import process_chat
from app.auth.middleware import get_current_user
from app.models.database import get_db
from app.models.schemas import (
    ChatMessageORM,
    ChatMessageResponse,
    ChatResponse,
    ChatSessionORM,
    ChatSessionResponse,
    EmployeeORM,
)
from app.services.ingest_service import parse_docx

router = APIRouter(prefix="/api/chat", tags=["chat"])


def _format_sse_event(event: str, data: dict) -> str:
    """Serialize a single SSE event."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _chunk_response_text(text: str, max_chunk_size: int = 140) -> list[str]:
    """Split assistant text into smaller SSE chunks without breaking layout badly."""
    content = text.strip()
    if not content:
        return []

    chunks: list[str] = []
    buffer = ""
    segments = re.split(r"(\n\n|\n|(?<=[.!?])\s+)", content)

    for segment in segments:
        if not segment:
            continue
        if buffer and len(buffer) + len(segment) > max_chunk_size:
            chunks.append(buffer)
            buffer = segment
            continue
        buffer += segment

    if buffer:
        chunks.append(buffer)

    return chunks


async def _get_or_create_session(
    message: str,
    conversation_id: Optional[str],
    current_user: EmployeeORM,
    db: AsyncSession,
) -> tuple[str, list[dict]]:
    """Create a new chat session or load an existing one with its history."""
    chat_history: list[dict] = []

    if not conversation_id:
        conversation_id = str(uuid.uuid4())
        title = message[:50] + "..." if len(message) > 50 else message
        session = ChatSessionORM(
            id=conversation_id,
            employee_id=current_user.id,
            title=title,
        )
        db.add(session)
        await db.commit()
        return conversation_id, chat_history

    result = await db.execute(
        select(ChatSessionORM).where(
            ChatSessionORM.id == conversation_id,
            ChatSessionORM.employee_id == current_user.id,
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msg_result = await db.execute(
        select(ChatMessageORM)
        .where(ChatMessageORM.session_id == conversation_id)
        .order_by(ChatMessageORM.created_at)
    )
    history_msgs = msg_result.scalars().all()
    chat_history = [{"role": msg.role, "content": msg.content} for msg in history_msgs]
    return conversation_id, chat_history


async def _get_owned_session(
    session_id: str,
    current_user: EmployeeORM,
    db: AsyncSession,
) -> ChatSessionORM:
    """Fetch a session and ensure it belongs to the current user."""
    result = await db.execute(
        select(ChatSessionORM).where(
            ChatSessionORM.id == session_id,
            ChatSessionORM.employee_id == current_user.id,
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return session


async def _extract_file_text(file: Optional[UploadFile]) -> tuple[str, Optional[str]]:
    """Read an optional .docx upload into plain text."""
    if not file:
        return "", None

    if not file.filename or not file.filename.endswith(".docx"):
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ file đính kèm .docx")

    with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as temp_file:
        shutil.copyfileobj(file.file, temp_file)
        temp_file_path = temp_file.name

    try:
        return parse_docx(temp_file_path), file.filename
    finally:
        os.remove(temp_file_path)


def _build_final_and_display_message(
    message: str,
    file_text: str,
    filename: Optional[str],
) -> tuple[str, str]:
    """Prepare the saved user message and the richer prompt sent to the agent."""
    if not file_text or not filename:
        return message, message

    final_message = f"{message}\n\n[Nội dung file đính kèm: {filename}]\n{file_text}"
    display_message = f"[Đính kèm: {filename}]\n{message}"
    return final_message, display_message


async def _persist_user_message(
    conversation_id: str,
    display_message: str,
    db: AsyncSession,
) -> None:
    """Save the user's visible message into chat history."""
    user_msg = ChatMessageORM(
        session_id=conversation_id,
        role="user",
        content=display_message,
    )
    db.add(user_msg)
    await db.commit()


async def _persist_assistant_message(
    conversation_id: str,
    content: str,
    db: AsyncSession,
) -> None:
    """Save the assistant reply and bump the session timestamp."""
    ai_msg = ChatMessageORM(
        session_id=conversation_id,
        role="assistant",
        content=content,
    )
    db.add(ai_msg)

    session_res = await db.execute(
        select(ChatSessionORM).where(ChatSessionORM.id == conversation_id)
    )
    session = session_res.scalar_one_or_none()
    if session:
        session.updated_at = func.now()

    await db.commit()


async def _prepare_chat_context(
    message: str,
    conversation_id: Optional[str],
    file: Optional[UploadFile],
    current_user: EmployeeORM,
    db: AsyncSession,
) -> tuple[str, list[dict], str]:
    """Prepare conversation metadata and persist the incoming user message."""
    conversation_id, chat_history = await _get_or_create_session(
        message=message,
        conversation_id=conversation_id,
        current_user=current_user,
        db=db,
    )
    file_text, filename = await _extract_file_text(file)
    final_message, display_message = _build_final_and_display_message(
        message=message,
        file_text=file_text,
        filename=filename,
    )
    await _persist_user_message(conversation_id, display_message, db)
    return conversation_id, chat_history, final_message

@router.post("", response_model=ChatResponse)
async def chat(
    message: str = Form(...),
    conversation_id: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    current_user: EmployeeORM = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Main chat endpoint: processes user messages through the AI agent."""
    conversation_id, chat_history, final_message = await _prepare_chat_context(
        message=message,
        conversation_id=conversation_id,
        file=file,
        current_user=current_user,
        db=db,
    )

    result = await process_chat(
        message=final_message,
        employee_id=current_user.id,
        employee_name=current_user.full_name,
        role=current_user.role,
        db=db,
        chat_history=chat_history,
    )

    await _persist_assistant_message(conversation_id, result["response"], db)

    return ChatResponse(
        response=result["response"],
        tool_call=result.get("tool_call"),
        conversation_id=conversation_id,
    )


@router.post("/stream")
async def stream_chat(
    message: str = Form(...),
    conversation_id: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    current_user: EmployeeORM = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Stream assistant responses over SSE so the UI can render incrementally."""
    conversation_id, chat_history, final_message = await _prepare_chat_context(
        message=message,
        conversation_id=conversation_id,
        file=file,
        current_user=current_user,
        db=db,
    )

    async def event_stream() -> AsyncIterator[str]:
        yield _format_sse_event("meta", {"conversation_id": conversation_id})

        try:
            result = await process_chat(
                message=final_message,
                employee_id=current_user.id,
                employee_name=current_user.full_name,
                role=current_user.role,
                db=db,
                chat_history=chat_history,
            )

            response_text = result["response"]
            await _persist_assistant_message(conversation_id, response_text, db)

            for chunk in _chunk_response_text(response_text):
                yield _format_sse_event("chunk", {"delta": chunk})

            if result.get("tool_call"):
                yield _format_sse_event("tool_call", {"tool_call": result["tool_call"]})

            yield _format_sse_event(
                "done",
                {
                    "response": response_text,
                    "tool_call": result.get("tool_call"),
                    "conversation_id": conversation_id,
                },
            )
        except HTTPException as exc:
            yield _format_sse_event(
                "error",
                {"detail": str(exc.detail), "status_code": exc.status_code},
            )
        except Exception as exc:
            yield _format_sse_event("error", {"detail": str(exc)})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

@router.get("/sessions", response_model=List[ChatSessionResponse])
async def get_sessions(
    current_user: EmployeeORM = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ChatSessionORM)
        .where(ChatSessionORM.employee_id == current_user.id)
        .order_by(desc(ChatSessionORM.updated_at))
    )
    return result.scalars().all()


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    current_user: EmployeeORM = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a single conversation and all of its messages."""
    session = await _get_owned_session(session_id, current_user, db)

    msg_result = await db.execute(
        select(ChatMessageORM).where(ChatMessageORM.session_id == session_id)
    )
    for message in msg_result.scalars().all():
        await db.delete(message)

    await db.delete(session)
    await db.commit()
    return {"message": "Conversation deleted"}


@router.delete("/sessions")
async def delete_all_sessions(
    current_user: EmployeeORM = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete all conversations for the current user."""
    sessions_result = await db.execute(
        select(ChatSessionORM).where(ChatSessionORM.employee_id == current_user.id)
    )
    sessions = sessions_result.scalars().all()

    for session in sessions:
        msg_result = await db.execute(
            select(ChatMessageORM).where(ChatMessageORM.session_id == session.id)
        )
        for message in msg_result.scalars().all():
            await db.delete(message)
        await db.delete(session)

    await db.commit()
    return {"message": "All conversations deleted"}

@router.get("/history/{session_id}", response_model=List[ChatMessageResponse])
async def get_history(
    session_id: str,
    current_user: EmployeeORM = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Verify ownership
    await _get_owned_session(session_id, current_user, db)
        
    msg_result = await db.execute(
        select(ChatMessageORM)
        .where(ChatMessageORM.session_id == session_id)
        .order_by(ChatMessageORM.created_at)
    )
    return msg_result.scalars().all()
