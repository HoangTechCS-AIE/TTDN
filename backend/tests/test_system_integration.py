import pytest
import asyncio
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.models.database import Base
from app.models.schemas import EmployeeORM, TicketORM, RoleEnum
from app.services.hr_service import resolve_employee_reference
from app.services.ticket_analytics_service import run_ticket_analytics_query
from app.agent.ticket_analytics import TicketAnalyticsQueryPlan

# Setup in-memory SQLite for integration testing
DATABASE_URL = "sqlite+aiosqlite:///:memory:"

import pytest_asyncio

@pytest_asyncio.fixture
async def db_session():
    engine = create_async_engine(DATABASE_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with SessionLocal() as session:
        # Create seed data
        admin = EmployeeORM(
            employee_code="ADMIN01",
            full_name="System Administrator",
            department="Board",
            role=RoleEnum.admin.value,
            base_salary=50000000
        )
        alice = EmployeeORM(
            employee_code="NV001",
            full_name="Alice Nguyen",
            department="Engineering",
            role=RoleEnum.employee.value,
            base_salary=20000000
        )
        bob = EmployeeORM(
            employee_code="NV002",
            full_name="Bob Tran",
            department="Engineering",
            role=RoleEnum.employee.value,
            base_salary=15000000
        )
        session.add_all([admin, alice, bob])
        await session.commit()
        
        # Add some tickets
        t1 = TicketORM(
            employee_id=alice.id,
            ticket_type="leave",
            status="approved",
            payload={"leave_type": "paid", "reason": "Vacation"},
            created_at=datetime.now() - timedelta(days=5)
        )
        t2 = TicketORM(
            employee_id=bob.id,
            ticket_type="missing_checkin",
            status="submitted",
            payload={"check_type": "check_in", "reason": "Forgot"},
            created_at=datetime.now() - timedelta(days=2)
        )
        session.add_all([t1, t2])
        await session.commit()
        
        yield session
    
    await engine.dispose()

@pytest.mark.asyncio
async def test_resolve_employee_by_code(db_session):
    employee, vi_err, en_error = await resolve_employee_reference(db_session, employee_name="NV001")
    assert employee is not None
    assert employee.full_name == "Alice Nguyen"
    assert vi_err is None

@pytest.mark.asyncio
async def test_ticket_analytics_integration(db_session):
    # Test as admin querying all tickets
    plan = TicketAnalyticsQueryPlan(
        metric="count",
        group_by="ticket_type",
        chart_type="pie",
        employee_scope="all"
    )
    
    result = await run_ticket_analytics_query(
        db_session,
        requester_employee_id=1, # Admin ID
        requester_role="admin",
        plan=plan
    )
    
    assert result["tool_call"] is not None
    assert result["tool_call"]["type"] == "chart"
    series = result["tool_call"]["series"]
    
    # Should find 1 leave and 1 missing_checkin
    leave_series = next(s for s in series if s["key"] == "leave")
    missing_series = next(s for s in series if s["key"] == "missing_checkin")
    
    assert leave_series["value"] == 1
    assert missing_series["value"] == 1

@pytest.mark.asyncio
async def test_rbac_security_integration(db_session):
    # Alice (ID=2) trying to query Bob's (ID=3) tickets
    plan = TicketAnalyticsQueryPlan(
        metric="count",
        group_by="ticket_type",
        chart_type="none",
        employee_scope="employee",
        employee_id=3 
    )
    
    result = await run_ticket_analytics_query(
        db_session,
        requester_employee_id=2, # Alice
        requester_role="employee",
        plan=plan
    )
    
    # Should be denied or limited to self
    assert result["tool_call"] is None
    assert "cần quyền Admin" in result["response"]
