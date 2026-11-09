"""Admin router: employee management and document upload."""

import asyncio
import logging
from pathlib import Path
from typing import List
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import get_db
from app.models.schemas import (
    AttendanceORM,
    ChatMessageORM,
    ChatSessionORM,
    DocumentLibraryItemResponse,
    EmployeeCreateRequest,
    EmployeeORM,
    EmployeeResponse,
    EmployeeUpdateRequest,
    LeaveBalanceORM,
    LlmConfigResponse,
    LlmConfigUpdateRequest,
    LoginRequest,
    LoginResponse,
    RoleEnum,
    TicketORM,
)
from app.auth.middleware import get_current_user, require_admin, create_access_token
from app.auth.passwords import hash_password, verify_password
from app.services.hr_service import get_all_employees, get_employee_by_code
from app.services.llm_settings_service import get_effective_llm_config, get_saved_llm_settings, save_llm_settings
from app.services.ingest_service import ingest_document, save_uploaded_document_locally, list_document_library_entries, delete_document_file
from app.storage.minio_client import upload_file as minio_upload
from app.storage.minio_client import delete_file as minio_delete

router = APIRouter(tags=["admin"])
logger = logging.getLogger(__name__)


async def _count_admin_accounts(db: AsyncSession) -> int:
    result = await db.execute(
        select(func.count())
        .select_from(EmployeeORM)
        .where(EmployeeORM.role == RoleEnum.admin.value)
    )
    return int(result.scalar_one())


# ── Auth ──────────────────────────────────────────────────
@router.post("/api/auth/login", response_model=LoginResponse)
async def login(request: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Check employee code + password and issue a JWT."""
    employee = await get_employee_by_code(db, request.employee_code)
    password_ok = employee is not None and await asyncio.to_thread(
        verify_password, request.password, employee.password_hash
    )
    if not password_ok:
        raise HTTPException(status_code=401, detail="Incorrect employee ID or password")

    token = create_access_token(data={"sub": employee.employee_code})
    return LoginResponse(
        access_token=token,
        employee_code=employee.employee_code,
        full_name=employee.full_name,
        role=employee.role,
    )


# ── LLM config (Admin) ───────────────────────────────────
def _llm_config_response() -> LlmConfigResponse:
    """Describe the effective config; the API key itself never leaves the server."""
    saved = get_saved_llm_settings()
    base_url, api_key, model = get_effective_llm_config()
    api_key = api_key or ""
    return LlmConfigResponse(
        base_url=base_url,
        model=model,
        has_api_key=bool(api_key),
        api_key_hint=f"…{api_key[-4:]}" if len(api_key) >= 12 else None,
        source="database" if saved else "env",
        updated_at=saved.updated_at if saved else None,
        updated_by=saved.updated_by if saved else None,
    )


@router.get("/api/admin/llm-config", response_model=LlmConfigResponse)
async def get_llm_config(current_user: EmployeeORM = Depends(require_admin)):
    return _llm_config_response()


@router.put("/api/admin/llm-config", response_model=LlmConfigResponse)
async def update_llm_config(
    request: LlmConfigUpdateRequest,
    current_user: EmployeeORM = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Save the chat LLM endpoint/key/model; takes effect on the next chat."""
    base_url = request.base_url.strip()
    model = request.model.strip()
    new_api_key = (request.api_key or "").strip()
    parsed = urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(status_code=400, detail="base_url must be an http(s) URL with a host.")
    if not model:
        raise HTTPException(status_code=400, detail="model must not be empty.")

    current_base_url, current_api_key, _ = get_effective_llm_config()
    # Otherwise an admin could point the stored key at a host they control and capture it.
    if not new_api_key and base_url != (current_base_url or "").strip():
        raise HTTPException(status_code=400, detail="Changing the endpoint requires re-entering the API key.")

    await save_llm_settings(db, base_url, new_api_key or current_api_key or "", model, current_user.employee_code)
    return _llm_config_response()


# ── Employee List (Admin) ────────────────────────────────
@router.get("/api/admin/employees", response_model=List[EmployeeResponse])
async def list_employees(
    current_user: EmployeeORM = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """List all employees (Admin only)."""
    employees = await get_all_employees(db)
    return employees

@router.post("/api/admin/employees", response_model=EmployeeResponse)
async def create_employee(
    request: EmployeeCreateRequest,
    current_user: EmployeeORM = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    existing = await get_employee_by_code(db, request.employee_code)
    if existing:
        raise HTTPException(status_code=400, detail="Employee ID already exists")
    
    emp = EmployeeORM(
        **request.model_dump(exclude={"password"}),
        password_hash=await asyncio.to_thread(hash_password, request.password),
    )
    db.add(emp)
    await db.commit()
    await db.refresh(emp)
    return emp

@router.put("/api/admin/employees/{emp_id}", response_model=EmployeeResponse)
async def update_employee(
    emp_id: int,
    request: EmployeeUpdateRequest,
    current_user: EmployeeORM = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(EmployeeORM).where(EmployeeORM.id == emp_id))
    emp = result.scalar_one_or_none()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    update_data = request.model_dump(exclude_unset=True)
    new_password = update_data.pop("password", None)
    next_role = update_data.get("role", emp.role)
    if emp.role == RoleEnum.admin.value and next_role != RoleEnum.admin.value:
        admin_count = await _count_admin_accounts(db)
        if admin_count <= 1:
            raise HTTPException(
                status_code=400,
                detail="At least one admin account must remain.",
            )

    for key, value in update_data.items():
        setattr(emp, key, value)
    if new_password:
        emp.password_hash = await asyncio.to_thread(hash_password, new_password)

    await db.commit()
    await db.refresh(emp)
    return emp

@router.delete("/api/admin/employees/{emp_id}")
async def delete_employee(
    emp_id: int,
    current_user: EmployeeORM = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(EmployeeORM).where(EmployeeORM.id == emp_id))
    emp = result.scalar_one_or_none()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    if emp.id == current_user.id:
        raise HTTPException(
            status_code=400,
            detail="You cannot delete your own account.",
        )

    if emp.role == RoleEnum.admin.value:
        admin_count = await _count_admin_accounts(db)
        if admin_count <= 1:
            raise HTTPException(
                status_code=400,
                detail="At least one admin account must remain.",
            )

    session_ids_result = await db.execute(
        select(ChatSessionORM.id).where(ChatSessionORM.employee_id == emp_id)
    )
    session_ids = session_ids_result.scalars().all()
    if session_ids:
        await db.execute(
            delete(ChatMessageORM).where(ChatMessageORM.session_id.in_(session_ids))
        )
        await db.execute(
            delete(ChatSessionORM).where(ChatSessionORM.id.in_(session_ids))
        )

    await db.execute(delete(TicketORM).where(TicketORM.employee_id == emp_id))
    await db.execute(delete(AttendanceORM).where(AttendanceORM.employee_id == emp_id))
    await db.execute(delete(LeaveBalanceORM).where(LeaveBalanceORM.employee_id == emp_id))
    await db.delete(emp)
    await db.commit()
    return {"message": "Employee deleted successfully"}


@router.get("/api/admin/documents", response_model=List[DocumentLibraryItemResponse])
async def list_documents(
    current_user: EmployeeORM = Depends(require_admin),
):
    """List all documents that belong to the shared RAG knowledge base."""
    return list_document_library_entries()


# ── Document Upload (Admin) ──────────────────────────────
@router.post("/api/admin/upload")
async def upload_document(
    file: UploadFile = File(...),
    current_user: EmployeeORM = Depends(require_admin),
):
    """Upload a .docx file: store in MinIO and ingest into ChromaDB."""
    if not file.filename or not file.filename.lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="Only .docx files are supported.")

    file_data = await file.read()
    original_name = file.filename
    local_path, stored_name = save_uploaded_document_locally(original_name, file_data)
    storage_targets = ["local"]
    warnings = []
    uploaded_to_minio = False

    if stored_name != original_name:
        warnings.append(
            f"A file with the same name already existed, so it was saved as '{stored_name}' to avoid overwriting the previous upload."
        )

    try:
        minio_upload(stored_name, file_data, content_type=file.content_type)
        storage_targets.append("minio")
        uploaded_to_minio = True
    except Exception as exc:
        logger.warning("MinIO unavailable for %s: %s", stored_name, exc)
        warnings.append("MinIO is currently unavailable, so the file was stored in local storage only.")

    try:
        chunk_count = ingest_document(local_path, stored_name)
    except Exception as exc:
        logger.error("Knowledge base ingestion failed for %s: %s", stored_name, exc)

        try:
            Path(local_path).unlink(missing_ok=True)
        except Exception as cleanup_exc:
            logger.warning("Failed to rollback local upload %s: %s", local_path, cleanup_exc)

        if uploaded_to_minio:
            try:
                minio_delete(stored_name)
            except Exception as cleanup_exc:
                logger.warning("Failed to rollback MinIO upload %s: %s", stored_name, cleanup_exc)

        raise HTTPException(
            status_code=500,
            detail="The document upload was received, but ingestion into the knowledge base failed.",
        ) from exc

    message = f"Document '{stored_name}' was uploaded and processed successfully."
    if warnings:
        message = f"{message} {' '.join(warnings)}"

    return {
        "message": message,
        "chunks_created": chunk_count,
        "storage_targets": storage_targets,
        "stored_filename": stored_name,
        "warnings": warnings,
    }


@router.delete("/api/admin/documents/{filename}")
async def delete_document(
    filename: str,
    current_user: EmployeeORM = Depends(require_admin),
):
    """Delete an uploaded document and its vector embeddings."""
    try:
        delete_document_file(filename)
        return {"message": f"Document '{filename}' was deleted successfully."}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        logger.error("Error deleting document %s: %s", filename, exc)
        raise HTTPException(status_code=500, detail="Unable to delete the document. Check the system logs.")
