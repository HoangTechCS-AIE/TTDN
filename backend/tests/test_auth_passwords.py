import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.auth.passwords import hash_password, verify_password
from app.models.database import Base, add_missing_columns
from app.models.schemas import (
    EmployeeCreateRequest,
    EmployeeORM,
    EmployeeUpdateRequest,
    LoginRequest,
    RoleEnum,
)
from app.routers.admin import create_employee, login, update_employee


def test_verify_password_roundtrip_and_rejections():
    stored = hash_password("correct horse")

    assert verify_password("correct horse", stored)
    assert not verify_password("wrong horse", stored)
    assert not verify_password("correct horse", None)  # account without password
    assert not verify_password("correct horse", "garbage")
    assert stored != hash_password("correct horse")  # salted


@pytest_asyncio.fixture
async def db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)() as session:
        session.add_all([
            EmployeeORM(employee_code="ADMIN01", full_name="Admin", role=RoleEnum.admin.value,
                        password_hash=hash_password("admin-pass")),
            EmployeeORM(employee_code="OLD01", full_name="No Password", role=RoleEnum.employee.value),
        ])
        await session.commit()
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_login_requires_the_right_password(db):
    ok = await login(LoginRequest(employee_code="ADMIN01", password="admin-pass"), db=db)
    assert ok.access_token and ok.role == RoleEnum.admin

    for code, password in [("ADMIN01", "wrong-pass"), ("OLD01", ""), ("OLD01", "anything"), ("NOPE", "admin-pass")]:
        with pytest.raises(HTTPException) as exc_info:
            await login(LoginRequest(employee_code=code, password=password), db=db)
        assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_admin_sets_and_changes_passwords(db):
    admin = (await db.execute(text("SELECT id FROM employees WHERE employee_code='ADMIN01'"))).scalar_one()
    admin_user = await db.get(EmployeeORM, admin)

    created = await create_employee(
        EmployeeCreateRequest(employee_code="NV100", full_name="New Hire", password="first-pass"),
        current_user=admin_user, db=db,
    )
    assert await login(LoginRequest(employee_code="NV100", password="first-pass"), db=db)

    await update_employee(created.id, EmployeeUpdateRequest(full_name="Renamed"), current_user=admin_user, db=db)
    assert await login(LoginRequest(employee_code="NV100", password="first-pass"), db=db)  # kept

    await update_employee(created.id, EmployeeUpdateRequest(password="second-pass"), current_user=admin_user, db=db)
    with pytest.raises(HTTPException):
        await login(LoginRequest(employee_code="NV100", password="first-pass"), db=db)
    assert await login(LoginRequest(employee_code="NV100", password="second-pass"), db=db)


def test_password_too_short_is_rejected():
    with pytest.raises(ValueError):
        EmployeeCreateRequest(employee_code="NV1", full_name="x", password="short")


@pytest.mark.asyncio
async def test_add_missing_columns_upgrades_old_employees_table():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.execute(text("CREATE TABLE employees (id INTEGER PRIMARY KEY, employee_code VARCHAR)"))
        await conn.run_sync(add_missing_columns)
        await conn.run_sync(add_missing_columns)  # idempotent
        columns = await conn.run_sync(lambda c: {col["name"] for col in inspect(c).get_columns("employees")})
    await engine.dispose()

    assert "password_hash" in columns
