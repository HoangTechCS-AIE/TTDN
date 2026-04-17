"""HR data service: employee lookups, attendance, leave balance queries."""

from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schemas import EmployeeORM, AttendanceORM, LeaveBalanceORM


async def get_employee_by_code(db: AsyncSession, employee_code: str) -> Optional[EmployeeORM]:
    """Fetch a single employee by their code."""
    result = await db.execute(
        select(EmployeeORM).where(EmployeeORM.employee_code == employee_code)
    )
    return result.scalar_one_or_none()


async def get_employee_by_id(db: AsyncSession, employee_id: int) -> Optional[EmployeeORM]:
    """Fetch a single employee by ID."""
    result = await db.execute(
        select(EmployeeORM).where(EmployeeORM.id == employee_id)
    )
    return result.scalar_one_or_none()


async def get_all_employees(db: AsyncSession) -> List[EmployeeORM]:
    """Get all employees (Admin only)."""
    result = await db.execute(select(EmployeeORM).order_by(EmployeeORM.full_name))
    return result.scalars().all()


async def get_employee_info_text(db: AsyncSession, employee_id: int) -> str:
    """Build a natural-language summary of an employee's info for the LLM."""
    emp = await get_employee_by_id(db, employee_id)
    if not emp:
        return "Không tìm thấy thông tin nhân viên."

    # Leave balance
    leave_result = await db.execute(
        select(LeaveBalanceORM).where(
            LeaveBalanceORM.employee_id == employee_id,
            LeaveBalanceORM.year == 2026,
        )
    )
    leave = leave_result.scalar_one_or_none()

    # Recent attendance (last 7 records)
    att_result = await db.execute(
        select(AttendanceORM)
        .where(AttendanceORM.employee_id == employee_id)
        .order_by(AttendanceORM.date.desc())
        .limit(7)
    )
    attendances = att_result.scalars().all()

    info_lines = [
        f"📋 Thông tin nhân viên:",
        f"- Họ tên: {emp.full_name}",
        f"- Mã NV: {emp.employee_code}",
        f"- Phòng ban: {emp.department or 'N/A'}",
        f"- Chức vụ: {emp.position or 'N/A'}",
        f"- Cấp bậc: {emp.level or 'N/A'}",
        f"- Lương cơ bản: {emp.base_salary:,.0f} VND" if emp.base_salary else "- Lương: Chưa cập nhật",
    ]

    if leave:
        remaining = leave.total_days - leave.used_days
        info_lines.append(f"\n📅 Phép năm {leave.year}:")
        info_lines.append(f"- Tổng: {leave.total_days} ngày | Đã dùng: {leave.used_days} | Còn lại: {remaining}")

    if attendances:
        info_lines.append(f"\n⏰ Chấm công gần đây:")
        for att in attendances:
            ci = att.check_in.strftime("%H:%M") if att.check_in else "---"
            co = att.check_out.strftime("%H:%M") if att.check_out else "---"
            info_lines.append(f"- {att.date}: Vào {ci} | Ra {co}")

    return "\n".join(info_lines)
