import asyncio
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.models.database import AsyncSessionLocal
from app.agent.agent import process_chat
from app.config import settings

async def main():
    print(f"Connecting to LLM API: {settings.OPENAI_API_BASE_OAUTH}")
    start = time.time()
    
    async with AsyncSessionLocal() as session:
        try:
            print("Sending request to process_chat...")
            result = await asyncio.wait_for(
                process_chat(
                    message="Quy chế thưởng Tết là gì?",
                    employee_id=1,
                    employee_name="Tester",
                    role="employee",
                    db=session,
                    chat_history=[]
                ),
                timeout=15.0
            )
            print(f"Result in {time.time() - start:.2f}s:")
            print(result)
        except asyncio.TimeoutError:
            print(f"Timeout after {time.time() - start:.2f}s!")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
