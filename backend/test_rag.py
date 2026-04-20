import asyncio
import os
import sys

# Add backend dir to sys.path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.services.rag_service import search_policies
from app.services.ingest_service import ensure_policy_index_synced

async def main():
    print("Forcing sync...")
    ensure_policy_index_synced(force=True)
    
    print("\n--- Test RAG Search ---")
    query = "số ngày nghỉ phép năm"
    print(f"Query: {query}")
    results = search_policies(query, k=2)
    print(results)
    
    print("\n--- Test Lexical Normalization ---")
    query_no_marks = "nghi phep"
    print(f"Query: {query_no_marks}")
    results_no_marks = search_policies(query_no_marks, k=2)
    print(results_no_marks)

if __name__ == "__main__":
    asyncio.run(main())
