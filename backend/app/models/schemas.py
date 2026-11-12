"""Pydantic schemas and SQLAlchemy ORM models for ChatHRMS."""

from datetime import date, time, datetime, timezone
from typing import Optional, Literal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator, model_validator
from sqlalchemy import Column, Integer, String, Float, Date, Time, DateTime, ForeignKey, JSON, Text
from sqlalchemy.sql import func

from app.models.database import Base


def serialize_utc_datetime(value: Optional[datetime]) -> Optional[str]:
    """Serialize naive SQLite timestamps as UTC-aware ISO 8601 strings."""
    if value is None:
        return None

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)

    return value.isoformat().replace("+00:00", "Z")


# ═══════════════════════════════════════════════════════════
# SQLAlchemy ORM Models
# ═══════════════════════════════════════════════════════════

class EmployeeORM(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)
    employee_code = Column(String, unique=True, nullable=False, index=True)
    full_name = Column(String, nullable=False)
    department = Column(String)
    position = Column(String)
    level = Column(String)
    base_salary = Column(Float)
    role = Column(String, default="employee")  # 'employee' | 'admin'
    password_hash = Column(String)  # NULL = cannot log in until an admin sets a password
    created_at = Column(DateTime, server_default=func.now())


class AttendanceORM(Base):
    __tablename__ = "attendance"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)
    date = Column(Date, nullable=False)
    check_in = Column(Time)
    check_out = Column(Time)


class LeaveBalanceORM(Base):
    __tablename__ = "leave_balance"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)
    year = Column(Integer, nullable=False)
    total_days = Column(Float, default=12.0)
    used_days = Column(Float, default=0.0)


class TicketORM(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)
    ticket_type = Column(String, nullable=False)  # 'leave' | 'missing_checkin'
    status = Column(String, default="submitted")  # 'submitted' | 'approved' | 'rejected'
    payload = Column(JSON, nullable=False)
    created_at = Column(DateTime, server_default=func.now())


class ChatSessionORM(Base):
    __tablename__ = "chat_sessions"

    id = Column(String, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)
    title = Column(String, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ChatMessageORM(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("chat_sessions.id"), nullable=False)
    role = Column(String, nullable=False)  # 'user' | 'assistant'
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.now())


class LlmSettingsORM(Base):
    """Admin-saved chat LLM config; a single row (id=1). Absent = use the OPENAI_* env vars."""
    __tablename__ = "llm_settings"

    id = Column(Integer, primary_key=True)
    base_url = Column(String, nullable=False)
    api_key = Column(String, nullable=False, default="")
    model = Column(String, nullable=False)
    updated_at = Column(DateTime)
    updated_by = Column(String)  # employee_code of the admin who saved it


# ═══════════════════════════════════════════════════════════
# Pydantic Schemas (API Request/Response)
# ═══════════════════════════════════════════════════════════

class RoleEnum(str, Enum):
    employee = "employee"
    admin = "admin"


# --- Auth ---
class LoginRequest(BaseModel):
    employee_code: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    employee_code: str
    full_name: str
    role: RoleEnum


# --- Employee ---
class EmployeeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_code: str
    full_name: str
    department: Optional[str] = None
    position: Optional[str] = None
    level: Optional[str] = None
    base_salary: Optional[float] = None
    role: RoleEnum

class EmployeeCreateRequest(BaseModel):
    employee_code: str
    full_name: str
    department: Optional[str] = None
    position: Optional[str] = None
    level: Optional[str] = None
    base_salary: Optional[float] = None
    role: RoleEnum = RoleEnum.employee
    password: str = Field(min_length=8)

class EmployeeUpdateRequest(BaseModel):
    employee_code: Optional[str] = None
    full_name: Optional[str] = None
    department: Optional[str] = None
    position: Optional[str] = None
    level: Optional[str] = None
    base_salary: Optional[float] = None
    role: Optional[RoleEnum] = None
    password: Optional[str] = Field(default=None, min_length=8)  # omitted = keep the current password


# --- LLM config (admin) ---
class LlmConfigUpdateRequest(BaseModel):
    base_url: str
    model: str
    api_key: Optional[str] = None  # null/blank = keep the current key


class LlmConfigResponse(BaseModel):
    base_url: str
    model: str
    has_api_key: bool
    api_key_hint: Optional[str] = None
    source: Literal["database", "env"]
    updated_at: Optional[datetime] = None
    updated_by: Optional[str] = None

    @field_serializer("updated_at")
    def serialize_updated_at(self, value: Optional[datetime]) -> Optional[str]:
        return serialize_utc_datetime(value)


class DocumentLibraryItemResponse(BaseModel):
    name: str
    source: str
    size_bytes: int
    modified_at: datetime
    storage_targets: list[str]
    searchable: bool = True

# --- Attendance ---
class AttendanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    date: date
    check_in: Optional[time] = None
    check_out: Optional[time] = None


# --- Leave Balance ---
class LeaveBalanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    year: int
    total_days: float
    used_days: float
    remaining_days: float


# --- Ticket ---
class TicketTypeEnum(str, Enum):
    leave = "leave"
    missing_checkin = "missing_checkin"


class TicketStatusEnum(str, Enum):
    submitted = "submitted"
    approved = "approved"
    rejected = "rejected"


class LeavePayload(BaseModel):
    date_from: date
    date_to: date
    leave_type: Literal["paid", "unpaid"] = Field(
        description="Leave type: paid or unpaid"
    )
    reason: str = Field(min_length=1)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Reason must not be empty.")
        return value

    @model_validator(mode="after")
    def validate_date_range(self):
        if self.date_to < self.date_from:
            raise ValueError("End date must be on or after the start date.")
        return self


class MissingCheckinPayload(BaseModel):
    date: date
    expected_time: time
    check_type: Literal["check_in", "check_out"] = Field(
        default="check_in",
        description="'check_in' or 'check_out'"
    )
    reason: str = Field(min_length=1)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Reason must not be empty.")
        return value


class TicketCreateRequest(BaseModel):
    ticket_type: TicketTypeEnum
    payload: dict


class TicketStatusUpdateRequest(BaseModel):
    status: TicketStatusEnum


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    ticket_type: str
    status: str
    payload: dict
    created_at: Optional[datetime] = None

    @field_serializer("created_at")
    def serialize_created_at(self, value: Optional[datetime]) -> Optional[str]:
        return serialize_utc_datetime(value)


# --- Chat ---
class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    tool_call: Optional[dict] = None  # For GenUI: form data to render
    conversation_id: Optional[str] = None
    trace: Optional[dict] = None  # route, tools, duration_ms; consumed by the external test tool


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> str:
        serialized = serialize_utc_datetime(value)
        return serialized or ""


class ChatSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at", "updated_at")
    def serialize_timestamp(self, value: datetime) -> str:
        serialized = serialize_utc_datetime(value)
        return serialized or ""
