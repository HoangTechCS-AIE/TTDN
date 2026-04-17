"""Pydantic schemas and SQLAlchemy ORM models for ChatHRMS."""

from datetime import date, time, datetime
from typing import Optional, Literal
from enum import Enum

from pydantic import BaseModel, Field
from sqlalchemy import Column, Integer, String, Float, Date, Time, DateTime, ForeignKey, JSON, Text
from sqlalchemy.sql import func

from app.models.database import Base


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


# ═══════════════════════════════════════════════════════════
# Pydantic Schemas (API Request/Response)
# ═══════════════════════════════════════════════════════════

class RoleEnum(str, Enum):
    employee = "employee"
    admin = "admin"


# --- Auth ---
class LoginRequest(BaseModel):
    employee_code: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    employee_code: str
    full_name: str
    role: str


# --- Employee ---
class EmployeeResponse(BaseModel):
    id: int
    employee_code: str
    full_name: str
    department: Optional[str] = None
    position: Optional[str] = None
    level: Optional[str] = None
    base_salary: Optional[float] = None
    role: str

    class Config:
        from_attributes = True

class EmployeeCreateRequest(BaseModel):
    employee_code: str
    full_name: str
    department: Optional[str] = None
    position: Optional[str] = None
    level: Optional[str] = None
    base_salary: Optional[float] = None
    role: str = "employee"

class EmployeeUpdateRequest(BaseModel):
    employee_code: Optional[str] = None
    full_name: Optional[str] = None
    department: Optional[str] = None
    position: Optional[str] = None
    level: Optional[str] = None
    base_salary: Optional[float] = None
    role: Optional[str] = None


class DocumentLibraryItemResponse(BaseModel):
    name: str
    source: str
    size_bytes: int
    modified_at: datetime
    storage_targets: list[str]
    searchable: bool = True

# --- Attendance ---
class AttendanceResponse(BaseModel):
    id: int
    date: date
    check_in: Optional[time] = None
    check_out: Optional[time] = None

    class Config:
        from_attributes = True


# --- Leave Balance ---
class LeaveBalanceResponse(BaseModel):
    year: int
    total_days: float
    used_days: float
    remaining_days: float

    class Config:
        from_attributes = True


# --- Ticket ---
class TicketTypeEnum(str, Enum):
    leave = "leave"
    missing_checkin = "missing_checkin"


class TicketStatusEnum(str, Enum):
    submitted = "submitted"
    approved = "approved"
    rejected = "rejected"


class LeavePayload(BaseModel):
    date_from: str
    date_to: str
    leave_type: str = Field(
        description="Loại nghỉ phép: paid (có lương), unpaid (không lương), sick (ốm), maternity (thai sản)"
    )
    reason: str


class MissingCheckinPayload(BaseModel):
    date: str
    expected_time: str
    check_type: str = Field(
        default="check_in",
        description="'check_in' hoặc 'check_out'"
    )
    reason: str


class TicketCreateRequest(BaseModel):
    ticket_type: TicketTypeEnum
    payload: dict


class TicketStatusUpdateRequest(BaseModel):
    status: TicketStatusEnum


class TicketResponse(BaseModel):
    id: int
    employee_id: int
    ticket_type: str
    status: str
    payload: dict
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# --- Chat ---
class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    tool_call: Optional[dict] = None  # For GenUI: form data to render
    conversation_id: Optional[str] = None


class ChatMessageResponse(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True


class ChatSessionResponse(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
