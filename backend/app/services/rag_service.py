"""RAG service: retrieve relevant policy documents from ChromaDB."""

import logging
import re
from collections import Counter
from typing import List

from langchain_core.documents import Document

from app.services.ingest_service import (
    ensure_policy_index_synced,
    get_vectorstore,
    load_local_policy_chunks,
)

logger = logging.getLogger(__name__)
TOKEN_RE = re.compile(r"\w+", re.UNICODE)
STOP_WORDS = {
    "va", "la", "cua", "cho", "toi", "the", "nao", "nhu", "mot", "nhung",
    "duoc", "tren", "trong", "khi", "voi", "ve", "cac", "nay", "do", "co",
    "khong", "tai", "neu", "den", "tu", "vui", "long", "gi", "hoi",
}


def tokenize(text: str) -> List[str]:
    """Tokenize text into lowercase unicode word tokens."""
    return [token.lower() for token in TOKEN_RE.findall(text)]


def score_chunk(query: str, text: str) -> int:
    """Assign a simple lexical relevance score to a document chunk."""
    query_tokens = [
        token for token in tokenize(query)
        if len(token) > 1 and token not in STOP_WORDS
    ]
    if not query_tokens:
        return 0

    text_lower = text.lower()
    text_tokens = Counter(tokenize(text))
    score = 0

    if query.strip().lower() in text_lower:
        score += 12

    for token in query_tokens:
        score += min(text_tokens.get(token, 0), 5)

    for idx in range(len(query_tokens) - 1):
        if f"{query_tokens[idx]} {query_tokens[idx + 1]}" in text_lower:
            score += 3

    return score


def lexical_search_policies(query: str, k: int = 4) -> List[Document]:
    """Fallback search that works even when embeddings are unavailable."""
    scored_chunks = []
    for chunk in load_local_policy_chunks():
        score = score_chunk(query, chunk["text"])
        if score <= 0:
            continue
        scored_chunks.append((
            score,
            Document(page_content=chunk["text"], metadata=chunk["metadata"]),
        ))

    scored_chunks.sort(key=lambda item: item[0], reverse=True)
    return [doc for _, doc in scored_chunks[:k]]


def search_policies(query: str, k: int = 4) -> str:
    """Search ChromaDB for relevant HR policy chunks.

    Returns a formatted string of relevant document snippets for the LLM.
    """
    results = []
    try:
        ensure_policy_index_synced()
        vectorstore = get_vectorstore()
        results = vectorstore.similarity_search(query, k=k)
    except Exception as exc:
        logger.warning("Vector policy search unavailable, falling back to lexical search: %s", exc)

    if not results:
        results = lexical_search_policies(query, k=k)

    if not results:
        return "Không tìm thấy tài liệu nào liên quan đến câu hỏi của bạn."

    formatted_chunks = []
    for i, doc in enumerate(results, 1):
        source = doc.metadata.get("source", "Unknown")
        formatted_chunks.append(
            f"--- Tài liệu {i} (Nguồn: {source}) ---\n{doc.page_content}"
        )

    return "\n\n".join(formatted_chunks)
