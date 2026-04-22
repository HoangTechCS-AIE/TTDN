import pytest

from app.agent import agent as agent_module
from app.agent.employee_lookup import (
    EmployeeLookupPlan,
    build_employee_lookup_result,
    parse_employee_lookup_result,
)
from app.agent.agent import resolve_lookup_employee_id
from app.models.schemas import EmployeeORM


def test_employee_lookup_plan_round_trip_preserves_target():
    raw = build_employee_lookup_result(
        employee_scope="employee",
        employee_name="Nguyen Van A",
    )

    parsed = parse_employee_lookup_result(raw)

    assert parsed == EmployeeLookupPlan(
        employee_scope="employee",
        employee_id=None,
        employee_name="Nguyen Van A",
    )


@pytest.mark.asyncio
async def test_admin_can_resolve_specific_employee_lookup(monkeypatch):
    async def fake_resolve_employee_reference(*args, **kwargs):
        return (
            EmployeeORM(
                id=7,
                employee_code="NV007",
                full_name="Nguyen Van A",
                department="Engineering",
                role="employee",
            ),
            None,
            None,
        )

    monkeypatch.setattr(agent_module, "resolve_employee_reference", fake_resolve_employee_reference)

    target_id, error = await resolve_lookup_employee_id(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        employee_scope="employee",
        employee_id=None,
        employee_name="Nguyen Van A",
    )

    assert target_id == 7
    assert error is None


@pytest.mark.asyncio
async def test_non_admin_cannot_resolve_other_employee_lookup():
    target_id, error = await resolve_lookup_employee_id(
        db=object(),
        requester_employee_id=2,
        requester_role="employee",
        employee_scope="employee",
        employee_id=7,
        employee_name=None,
    )

    assert target_id is None
    assert error is not None
    assert "không có quyền" in error["response"].lower()
