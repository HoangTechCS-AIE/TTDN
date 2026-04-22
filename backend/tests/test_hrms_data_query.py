import asyncio
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.agent.hrms_data_query import (
    HRMSDataQueryPlan,
    build_hrms_data_query_result,
    parse_hrms_data_query_result,
)
from app.models.database import Base
from app.models.schemas import (
    EmployeeORM,
    LeaveBalanceORM,
    RoleEnum,
    TicketORM,
    TicketStatusEnum,
    TicketTypeEnum,
)
from app.services.hrms_data_service import describe_hrms_schema, run_hrms_data_query


DATABASE_URL = "sqlite+aiosqlite:///:memory:"


def test_hrms_data_query_plan_round_trip_preserves_filters():
    raw = build_hrms_data_query_result(
        dataset="leave_balance",
        metric="used_days",
        group_by="employee",
        answer_style="list",
        chart_type="bar",
        employee_scope="all",
        department="Engineering",
        year=2026,
        only_nonzero=True,
        top_n=5,
    )

    parsed = parse_hrms_data_query_result(raw)

    assert parsed == HRMSDataQueryPlan(
        dataset="leave_balance",
        metric="used_days",
        group_by="employee",
        answer_style="list",
        chart_type="bar",
        employee_scope="all",
        employee_id=None,
        employee_name=None,
        department="Engineering",
        role=None,
        status=None,
        leave_type=None,
        year=2026,
        date_from=None,
        date_to=None,
        relative_period=None,
        only_nonzero=True,
        top_n=5,
    )


def test_schema_description_mentions_leave_balance_used_days():
    result = describe_hrms_schema(topic="đã nghỉ rồi")

    assert "leave_balance.used_days" in result
    assert "used_days > 0" in result


def test_leave_balance_query_can_list_employees_with_used_days():
    async def scenario():
        engine = create_async_engine(DATABASE_URL)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        session_factory = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

        async with session_factory() as session:
            alice = EmployeeORM(
                employee_code="NV001",
                full_name="Alice Nguyen",
                department="Engineering",
                role=RoleEnum.employee.value,
            )
            bob = EmployeeORM(
                employee_code="NV002",
                full_name="Bob Tran",
                department="Engineering",
                role=RoleEnum.employee.value,
            )
            carol = EmployeeORM(
                employee_code="NV003",
                full_name="Carol Le",
                department="HR",
                role=RoleEnum.employee.value,
            )
            session.add_all([alice, bob, carol])
            await session.commit()
            await session.refresh(alice)
            await session.refresh(bob)
            await session.refresh(carol)

            session.add_all(
                [
                    LeaveBalanceORM(employee_id=alice.id, year=2026, total_days=12, used_days=3),
                    LeaveBalanceORM(employee_id=bob.id, year=2026, total_days=12, used_days=0),
                    LeaveBalanceORM(employee_id=carol.id, year=2026, total_days=14, used_days=2),
                ]
            )
            await session.commit()

            result = await run_hrms_data_query(
                session,
                requester_employee_id=alice.id,
                requester_role=RoleEnum.admin.value,
                plan=HRMSDataQueryPlan(
                    dataset="leave_balance",
                    metric="used_days",
                    group_by="employee",
                    answer_style="list",
                    chart_type="bar",
                    employee_scope="all",
                    only_nonzero=True,
                ),
            )

            assert "Alice Nguyen" in result["response"]
            assert "Carol Le" in result["response"]
            assert "Bob Tran" not in result["response"]
            assert result["tool_call"] is not None
            assert result["tool_call"]["chart_type"] == "bar"
            assert result["tool_call"]["series"] == [
                {"key": str(alice.id), "label": "Alice Nguyen (NV001)", "value": 3, "color": "#2563eb"},
                {"key": str(carol.id), "label": "Carol Le (NV003)", "value": 2, "color": "#0f766e"},
            ]

        await engine.dispose()

    asyncio.run(scenario())


def test_leave_balance_total_with_only_nonzero_keeps_real_sum():
    async def scenario():
        engine = create_async_engine(DATABASE_URL)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        session_factory = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

        async with session_factory() as session:
            alice = EmployeeORM(
                employee_code="NV001",
                full_name="Alice Nguyen",
                department="Engineering",
                role=RoleEnum.employee.value,
            )
            bob = EmployeeORM(
                employee_code="NV002",
                full_name="Bob Tran",
                department="Engineering",
                role=RoleEnum.employee.value,
            )
            session.add_all([alice, bob])
            await session.commit()
            await session.refresh(alice)
            await session.refresh(bob)

            session.add_all(
                [
                    LeaveBalanceORM(employee_id=alice.id, year=2026, total_days=12, used_days=3),
                    LeaveBalanceORM(employee_id=bob.id, year=2026, total_days=12, used_days=0),
                ]
            )
            await session.commit()

            result = await run_hrms_data_query(
                session,
                requester_employee_id=alice.id,
                requester_role=RoleEnum.admin.value,
                plan=HRMSDataQueryPlan(
                    dataset="leave_balance",
                    metric="used_days",
                    group_by="none",
                    answer_style="summary",
                    chart_type="none",
                    employee_scope="all",
                    only_nonzero=True,
                ),
            )

            assert "hiện là 3" in result["response"]
            assert result["tool_call"] is None

        await engine.dispose()

    asyncio.run(scenario())


def test_leave_balance_year_chart_is_chronological():
    async def scenario():
        engine = create_async_engine(DATABASE_URL)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        session_factory = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

        async with session_factory() as session:
            alice = EmployeeORM(
                employee_code="NV001",
                full_name="Alice Nguyen",
                department="Engineering",
                role=RoleEnum.employee.value,
            )
            session.add(alice)
            await session.commit()
            await session.refresh(alice)

            session.add_all(
                [
                    LeaveBalanceORM(employee_id=alice.id, year=2026, total_days=12, used_days=4),
                    LeaveBalanceORM(employee_id=alice.id, year=2024, total_days=12, used_days=6),
                    LeaveBalanceORM(employee_id=alice.id, year=2025, total_days=12, used_days=1),
                ]
            )
            await session.commit()

            result = await run_hrms_data_query(
                session,
                requester_employee_id=alice.id,
                requester_role=RoleEnum.admin.value,
                plan=HRMSDataQueryPlan(
                    dataset="leave_balance",
                    metric="used_days",
                    group_by="year",
                    answer_style="summary",
                    chart_type="line",
                    employee_scope="all",
                ),
            )

            assert result["tool_call"] is not None
            assert result["tool_call"]["chart_type"] == "line"
            assert result["tool_call"]["series"] == [
                {"key": "2024", "label": "2024", "value": 6, "color": "#2563eb"},
                {"key": "2025", "label": "2025", "value": 1, "color": "#0f766e"},
                {"key": "2026", "label": "2026", "value": 4, "color": "#f59e0b"},
            ]

        await engine.dispose()

    asyncio.run(scenario())


def test_leave_ticket_year_grouping_splits_cross_year_leave_days():
    async def scenario():
        engine = create_async_engine(DATABASE_URL)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        session_factory = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

        async with session_factory() as session:
            alice = EmployeeORM(
                employee_code="NV001",
                full_name="Alice Nguyen",
                department="Engineering",
                role=RoleEnum.employee.value,
            )
            session.add(alice)
            await session.commit()
            await session.refresh(alice)

            session.add(
                TicketORM(
                    employee_id=alice.id,
                    ticket_type=TicketTypeEnum.leave.value,
                    status=TicketStatusEnum.approved.value,
                    payload={
                        "date_from": "2025-12-31",
                        "date_to": "2026-01-02",
                        "leave_type": "paid",
                        "reason": "Family trip",
                    },
                    created_at=datetime(2025, 12, 1, 9, 0, 0),
                )
            )
            await session.commit()

            result = await run_hrms_data_query(
                session,
                requester_employee_id=alice.id,
                requester_role=RoleEnum.admin.value,
                plan=HRMSDataQueryPlan(
                    dataset="leave_tickets",
                    metric="leave_days",
                    group_by="year",
                    answer_style="summary",
                    chart_type="line",
                    employee_scope="all",
                ),
            )

            assert result["tool_call"] is not None
            assert result["tool_call"]["series"] == [
                {"key": "2025", "label": "2025", "value": 1, "color": "#2563eb"},
                {"key": "2026", "label": "2026", "value": 2, "color": "#0f766e"},
            ]

        await engine.dispose()

    asyncio.run(scenario())
