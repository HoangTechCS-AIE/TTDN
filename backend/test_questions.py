
import asyncio
import os
import sys
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

# Add backend to path
sys.path.append(os.path.join(os.getcwd(), "backend"))

from app.models.database import engine, Base, async_session
from app.models.schemas import EmployeeORM
from app.agent.agent import process_chat
from app.services.ingest_service import ensure_policy_index_synced

QUESTIONS_VI = [
    "Công ty có thưởng tháng 13 không?",
    "Chính sách thưởng Tết của công ty là gì?",
    "Nhân viên được nghỉ bao nhiêu ngày phép năm?",
    "Quy định về nghỉ ốm như thế nào?",
    "Công ty quy định thế nào về quấy rối nơi làm việc?",
    "Bộ quy tắc ứng xử nói gì về giao tiếp với đồng nghiệp?",
    "Có được làm thêm ngoài công ty không?",
    "Công ty có cấm tiết lộ lương không?",
    "Điều kiện để tham gia khóa đào tạo nội bộ là gì?",
    "Công ty hỗ trợ thi chứng chỉ như thế nào?",
    "Nếu nghỉ việc thì quy trình offboarding gồm những bước nào?",
    "Onboarding ngày đầu cần chuẩn bị gì?",
    "Ban đời sống hỗ trợ những gì cho nhân viên?",
    "Quy chế chi tiêu công đoàn gồm các khoản chi nào?",
    "Quy định về bảo mật thông tin của công ty là gì?",
    "Công ty có quy định về check-in/check-out hộ không?",
    "Chính sách OT được tính như thế nào?",
    "Khi nào lương được trả?",
    "Có phụ cấp ăn trưa hay gửi xe không?",
    "Công ty có hỗ trợ teambuilding bộ phận không?"
]

QUESTIONS_EN = [
    "Does the company provide a 13th-month bonus?",
    "What is the Tet bonus policy?",
    "How many annual leave days do employees get?",
    "What is the sick leave policy?",
    "What does the company say about workplace harassment?",
    "What does the code of conduct say about communication with colleagues?",
    "Am I allowed to work a second job outside the company?",
    "Does the company prohibit discussing salary information?",
    "What are the conditions for joining internal training programs?",
    "How does the company support certification exams?",
    "What are the offboarding steps if I resign?",
    "What should a new employee prepare on day one?",
    "What support does the Employee Welfare Committee provide?",
    "What expenses are allowed under the trade union spending policy?",
    "What is the company’s confidentiality policy?",
    "Is proxy check-in/check-out prohibited?",
    "How is overtime calculated?",
    "When is salary paid?",
    "Are there lunch or parking allowances?",
    "Does the company support department teambuilding?"
]

async def setup_test_user(db: AsyncSession):
    # Check if user exists
    result = await db.execute(select(EmployeeORM).where(EmployeeORM.employee_code == "TEST001"))
    user = result.scalar_one_or_none()
    if not user:
        user = EmployeeORM(
            employee_code="TEST001",
            full_name="Test User",
            department="HR",
            position="Specialist",
            level="L1",
            role="employee"
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
    return user

async def main():
    # Sync index
    print("Syncing policy index...")
    ensure_policy_index_synced()
    
    async with async_session() as db:
        user = await setup_test_user(db)
        
        print(f"\n--- TESTING VIETNAMESE QUESTIONS ---")
        for q in QUESTIONS_VI:
            print(f"\nQ: {q}")
            result = await process_chat(
                message=q,
                employee_id=user.id,
                employee_name=user.full_name,
                role=user.role,
                db=db
            )
            print(f"A:\n{result['response']}")
            
        print(f"\n--- TESTING ENGLISH QUESTIONS ---")
        for q in QUESTIONS_EN:
            print(f"\nQ: {q}")
            result = await process_chat(
                message=q,
                employee_id=user.id,
                employee_name=user.full_name,
                role=user.role,
                db=db
            )
            print(f"A:\n{result['response']}")

if __name__ == "__main__":
    asyncio.run(main())
