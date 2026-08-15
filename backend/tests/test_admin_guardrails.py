import asyncio
import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.database import Base
from app.models.schemas import EmployeeORM, EmployeeUpdateRequest, RoleEnum
from app.routers.admin import delete_employee, update_employee


DATABASE_URL = "sqlite+aiosqlite:///:memory:"


async def _create_db_session() -> tuple[AsyncSession, object]:
    engine = create_async_engine(DATABASE_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    session = session_factory()
    return session, engine


async def _create_employee(
    session: AsyncSession,
    *,
    employee_code: str,
    full_name: str,
    role: str,
) -> EmployeeORM:
    employee = EmployeeORM(
        employee_code=employee_code,
        full_name=full_name,
        department="Management" if role == RoleEnum.admin.value else "Engineering",
        position="Admin" if role == RoleEnum.admin.value else "Engineer",
        role=role,
    )
    session.add(employee)
    await session.commit()
    await session.refresh(employee)
    return employee


def test_admin_cannot_delete_own_account():
    async def scenario():
        session, engine = await _create_db_session()
        try:
            admin = await _create_employee(
                session,
                employee_code="ADMIN01",
                full_name="System Admin",
                role=RoleEnum.admin.value,
            )

            with pytest.raises(HTTPException) as exc_info:
                await delete_employee(admin.id, current_user=admin, db=session)

            assert exc_info.value.status_code == 400
            assert exc_info.value.detail == "You cannot delete your own account."
        finally:
            await session.close()
            await engine.dispose()

    asyncio.run(scenario())


def test_last_admin_cannot_be_downgraded():
    async def scenario():
        session, engine = await _create_db_session()
        try:
            admin = await _create_employee(
                session,
                employee_code="ADMIN01",
                full_name="System Admin",
                role=RoleEnum.admin.value,
            )

            with pytest.raises(HTTPException) as exc_info:
                await update_employee(
                    admin.id,
                    EmployeeUpdateRequest(role=RoleEnum.employee),
                    current_user=admin,
                    db=session,
                )

            assert exc_info.value.status_code == 400
            assert exc_info.value.detail == "At least one admin account must remain."
        finally:
            await session.close()
            await engine.dispose()

    asyncio.run(scenario())


def test_admin_can_delete_non_admin_employee():
    async def scenario():
        session, engine = await _create_db_session()
        try:
            admin = await _create_employee(
                session,
                employee_code="ADMIN01",
                full_name="System Admin",
                role=RoleEnum.admin.value,
            )
            employee = await _create_employee(
                session,
                employee_code="NV001",
                full_name="Regular Employee",
                role=RoleEnum.employee.value,
            )

            result = await delete_employee(
                employee.id,
                current_user=admin,
                db=session,
            )

            assert result == {"message": "Employee deleted successfully"}
        finally:
            await session.close()
            await engine.dispose()

    asyncio.run(scenario())
