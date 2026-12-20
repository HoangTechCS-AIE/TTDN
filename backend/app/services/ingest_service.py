"""Document ingestion service: parse .docx → chunk → embed → ChromaDB."""

from datetime import datetime
import json
import logging
import os
from pathlib import Path
import threading
from typing import List

from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from docx import Document as DocxDocument
from docx.document import Document as _Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import _Cell, Table
from docx.text.paragraph import Paragraph
from langchain_chroma import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.embeddings import Embeddings
from langchain_openai import OpenAIEmbeddings

from app.config import settings
from app.storage.minio_client import list_files as list_minio_files

logger = logging.getLogger(__name__)
LOCAL_EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
POLICY_INDEX_LOCK = threading.Lock()


class LocalMiniLMEmbeddings(Embeddings):
    """LangChain embeddings wrapper around Chroma's bundled MiniLM model."""

    def __init__(self):
        self._embedding_function = DefaultEmbeddingFunction()

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._embedding_function(texts)

    def embed_query(self, text: str) -> List[float]:
        return self.embed_documents([text])[0]


def iter_block_items(parent):
    """Yield each paragraph and table child within *parent*, in document order."""
    if isinstance(parent, _Document):
        parent_elm = parent.element.body
    elif isinstance(parent, _Cell):
        parent_elm = parent._tc
    else:
        raise ValueError("Invalid parent type")
        
    for child in parent_elm.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, parent)
        elif isinstance(child, CT_Tbl):
            yield Table(child, parent)


def table_as_fraction(table: Table) -> str:
    """Read a formula laid out as a 2-row table (cells merged down, numerator over denominator) as one line."""
    if len(table.rows) != 2:
        return ""
    top, bottom = table.rows[0].cells, table.rows[1].cells
    split = [i for i, (a, b) in enumerate(zip(top, bottom)) if a._tc is not b._tc]
    clean = lambda cell: " ".join(cell.text.split())
    if len(top) != len(bottom) or len(split) != 1 or not any(clean(c) == "=" for c in top):
        return ""
    parts, seen = [], set()
    for i, cell in enumerate(top):
        if i == split[0]:
            parts.append(f"({clean(cell)}) / ({clean(bottom[i])})")
        elif id(cell._tc) not in seen:
            parts.append(clean(cell))
        seen.add(id(cell._tc))
    return "Công thức: " + " ".join(part for part in parts if part)


def parse_docx(file_path: str) -> str:
    """Extract text from a .docx file, preserving tables and headers in order."""
    doc = DocxDocument(file_path)
    full_text = []
    
    try:
        for block in iter_block_items(doc):
            if isinstance(block, Paragraph):
                text = block.text.strip()
                if text:
                    style_name = block.style.name.lower() if block.style else ""
                    if 'heading' in style_name or 'title' in style_name:
                        full_text.append(f"\n# {text}\n")
                    else:
                        full_text.append(text)
            elif isinstance(block, Table) and table_as_fraction(block):
                full_text.append(table_as_fraction(block))
            elif isinstance(block, Table):
                full_text.append("\n[BẢNG DỮ LIỆU]")
                for row in block.rows:
                    row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                    if row_text:
                        full_text.append(f"- {row_text}")
                full_text.append("[KẾT THÚC BẢNG]\n")
    except Exception as exc:
        logger.warning(f"Using fallback parsing for {file_path} due to block iter error: {exc}")
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                full_text.append(paragraph.text)
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    full_text.append(row_text)

    return "\n\n".join(full_text)


def chunk_text(text: str, source_name: str) -> List[dict]:
    """Split text into overlapping chunks with metadata."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
        separators=["\n# ", "\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_text(text)
    return [
        {"text": chunk, "metadata": {"source": source_name, "chunk_index": i}}
        for i, chunk in enumerate(chunks)
    ]


def build_document_chunks(file_path: str | Path, source_name: str | None = None) -> List[dict]:
    """Parse a document and enrich its chunks with stable KB metadata."""
    path = Path(file_path)
    resolved_path = str(path.resolve())
    effective_source_name = source_name or path.name
    text = parse_docx(str(path))
    chunks = chunk_text(text, effective_source_name)

    for chunk in chunks:
        chunk["metadata"]["path"] = resolved_path
        chunk["metadata"]["document_name"] = path.stem

    return chunks


def ensure_local_upload_dir() -> Path:
    """Create the local upload directory if it does not exist yet."""
    upload_dir = Path(settings.LOCAL_UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    return upload_dir


def build_unique_upload_name(file_name: str) -> str:
    """Return a collision-free filename for uploaded documents."""
    safe_name = Path(file_name).name
    target_dir = ensure_local_upload_dir()
    candidate = Path(safe_name)
    counter = 1

    while (target_dir / candidate.name).exists():
        candidate = Path(f"{Path(safe_name).stem} ({counter}){Path(safe_name).suffix}")
        counter += 1

    return candidate.name


def save_uploaded_document_locally(file_name: str, file_data: bytes) -> tuple[str, str]:
    """Persist uploaded policy files locally for lexical fallback search."""
    stored_name = build_unique_upload_name(file_name)
    target_path = ensure_local_upload_dir() / stored_name
    target_path.write_bytes(file_data)
    return str(target_path), stored_name


def list_policy_documents() -> List[Path]:
    """Return all policy .docx files from bundled docs and local uploads."""
    documents = []
    seen = set()
    directories = [
        Path(settings.PUBLIC_DOCUMENTS_DIR),
        Path(settings.LOCAL_UPLOAD_DIR),
    ]

    for directory in directories:
        if not directory.exists():
            continue
        for file_path in sorted(directory.glob("*.docx")):
            resolved = file_path.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            documents.append(resolved)

    return documents


def load_local_policy_chunks() -> List[dict]:
    """Parse all local policy files and expose them as searchable chunks."""
    chunks = []
    for file_path in list_policy_documents():
        try:
            chunks.extend(build_document_chunks(file_path, file_path.name))
        except Exception as exc:
            logger.warning("Skipping unreadable policy file %s: %s", file_path, exc)
            continue

    return chunks


def get_embedding_backend_signature() -> str:
    """Return a stable signature for the configured embedding backend.

    Stored in the index manifest and compared on startup: whenever this string
    changes, ensure_policy_index_synced() rebuilds the collection. Dimensions are
    part of it because changing them yields vectors the existing collection
    cannot hold.
    """
    provider = settings.EMBEDDING_PROVIDER
    if provider == "openai":
        base_url = settings.EMBEDDING_BASE_URL or settings.OPENAI_API_BASE_OAUTH
        model = settings.EMBEDDING_MODEL
        dims = settings.EMBEDDING_DIMENSIONS or "native"
        return f"openai::{base_url}::{model}::{dims}"
    return f"local::{LOCAL_EMBEDDING_MODEL_NAME}"


def get_policy_index_state_path() -> Path:
    """Location of the manifest that tracks which files were indexed."""
    persist_dir = Path(settings.CHROMA_PERSIST_DIR)
    persist_dir.mkdir(parents=True, exist_ok=True)
    return persist_dir / "policy_index_state.json"


def load_policy_index_state() -> dict | None:
    """Read the vector index manifest if it exists."""
    state_path = get_policy_index_state_path()
    if not state_path.exists():
        return None

    try:
        return json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Unable to read policy index state %s: %s", state_path, exc)
        return None


def save_policy_index_state(state: dict) -> None:
    """Persist the current vector index manifest to disk."""
    state_path = get_policy_index_state_path()
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def build_policy_index_state() -> dict:
    """Capture the current file set and embedding backend for sync checks."""
    files = []
    for file_path in list_policy_documents():
        stat = file_path.stat()
        files.append({
            "path": str(file_path),
            "name": file_path.name,
            "size_bytes": stat.st_size,
            "modified_at_ns": stat.st_mtime_ns,
        })

    return {
        "embedding_backend": get_embedding_backend_signature(),
        "files": files,
    }


def build_chunk_id(metadata: dict) -> str:
    """Create a stable chunk id for a document chunk."""
    path = metadata.get("path") or metadata.get("source", "document")
    chunk_index = metadata.get("chunk_index", 0)
    return f"{path}::chunk::{chunk_index}"


def build_document_library_entry(file_path: Path, source: str, storage_targets: List[str]) -> dict:
    """Convert a document path into a frontend-friendly metadata payload."""
    stat = file_path.stat()
    return {
        "name": file_path.name,
        "source": source,
        "size_bytes": stat.st_size,
        "modified_at": datetime.fromtimestamp(stat.st_mtime),
        "storage_targets": storage_targets,
        "searchable": True,
    }


def list_document_library_entries() -> List[dict]:
    """List all bundled and uploaded policy files that feed the shared knowledge base."""
    entries = []
    minio_files = set()

    try:
        minio_files = set(list_minio_files())
    except Exception as exc:
        logger.warning("MinIO listing unavailable: %s", exc)

    bundled_dir = Path(settings.PUBLIC_DOCUMENTS_DIR)
    if bundled_dir.exists():
        for file_path in sorted(bundled_dir.glob("*.docx")):
            entries.append(build_document_library_entry(file_path, "bundled", ["bundled"]))

    uploaded_dir = Path(settings.LOCAL_UPLOAD_DIR)
    if uploaded_dir.exists():
        for file_path in sorted(uploaded_dir.glob("*.docx")):
            storage_targets = ["local"]
            if file_path.name in minio_files:
                storage_targets.append("minio")
            entries.append(build_document_library_entry(file_path, "uploaded", storage_targets))

    entries.sort(key=lambda item: item["modified_at"], reverse=True)
    return entries


def get_embeddings() -> Embeddings:
    """Get the configured embedding implementation."""
    if settings.EMBEDDING_PROVIDER == "openai":
        kwargs = {
            "model": settings.EMBEDDING_MODEL,
            "api_key": settings.EMBEDDING_API_KEY or settings.OPENAI_API_KEY_OAUTH,
            "base_url": settings.EMBEDDING_BASE_URL or settings.OPENAI_API_BASE_OAUTH,
        }
        # Only forward `dimensions` when configured — models that do not support
        # shortening reject the parameter outright.
        if settings.EMBEDDING_DIMENSIONS:
            kwargs["dimensions"] = settings.EMBEDDING_DIMENSIONS
        return OpenAIEmbeddings(**kwargs)

    return LocalMiniLMEmbeddings()


def get_vectorstore() -> Chroma:
    """Get or create the ChromaDB vector store."""
    embeddings = get_embeddings()
    return Chroma(
        collection_name=settings.CHROMA_COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=settings.CHROMA_PERSIST_DIR,
    )


def get_document_chunk_ids(vectorstore: Chroma, document_path: str) -> List[str]:
    """Return all chunk IDs currently indexed for a given document path."""
    result = vectorstore._collection.get(where={"path": document_path})
    return [chunk_id for chunk_id in result.get("ids", []) if chunk_id]


def upsert_document_chunks(
    chunks: List[dict],
    *,
    vectorstore: Chroma | None = None,
) -> int:
    """Replace the indexed chunks for one document with the latest content."""
    if not chunks:
        return 0

    store = vectorstore or get_vectorstore()
    document_path = str(chunks[0]["metadata"]["path"])
    existing_ids = get_document_chunk_ids(store, document_path)
    if existing_ids:
        store.delete(ids=existing_ids)

    texts = [chunk["text"] for chunk in chunks]
    metadatas = [chunk["metadata"] for chunk in chunks]
    ids = [build_chunk_id(metadata) for metadata in metadatas]
    store.add_texts(texts=texts, metadatas=metadatas, ids=ids)
    return len(chunks)


def delete_document_chunks(
    document_path: str,
    *,
    vectorstore: Chroma | None = None,
) -> int:
    """Delete all indexed chunks that belong to one document."""
    store = vectorstore or get_vectorstore()
    existing_ids = get_document_chunk_ids(store, document_path)
    if not existing_ids:
        return 0

    store.delete(ids=existing_ids)
    return len(existing_ids)


def ensure_policy_index_synced(force: bool = False) -> int:
    """Rebuild the Chroma collection when policy files or embedding backend change."""
    with POLICY_INDEX_LOCK:
        expected_state = build_policy_index_state()
        current_state = load_policy_index_state()
        vectorstore = get_vectorstore()

        try:
            collection_count = vectorstore._collection.count()
        except Exception as exc:
            logger.warning("Unable to inspect current policy vector collection: %s", exc)
            collection_count = 0

        state_matches = current_state == expected_state
        if not force and state_matches and (collection_count > 0 or not expected_state["files"]):
            return collection_count

        try:
            vectorstore.delete_collection()
        except Exception as exc:
            logger.warning("Unable to clear old policy vector collection: %s", exc)

        vectorstore = get_vectorstore()
        chunks = load_local_policy_chunks()
        if chunks:
            texts = [chunk["text"] for chunk in chunks]
            metadatas = [chunk["metadata"] for chunk in chunks]
            ids = [build_chunk_id(metadata) for metadata in metadatas]
            vectorstore.add_texts(texts=texts, metadatas=metadatas, ids=ids)

        save_policy_index_state(expected_state)
        return len(chunks)


def ingest_document(file_path: str, source_name: str) -> int:
    """Full pipeline: parse → chunk → embed → store in ChromaDB. Returns chunk count."""
    chunks = build_document_chunks(file_path, source_name)

    if not chunks:
        return 0

    try:
        upsert_document_chunks(chunks)
        save_policy_index_state(build_policy_index_state())
    except Exception as exc:
        logger.warning("Incremental vector ingestion unavailable for %s: %s", source_name, exc)
        try:
            ensure_policy_index_synced(force=True)
        except Exception as resync_exc:
            logger.error("Full KB resync failed after ingesting %s: %s", source_name, resync_exc)
            raise RuntimeError(
                f"Unable to ingest '{source_name}' into the knowledge base."
            ) from resync_exc

    return len(chunks)


def delete_document_file(filename: str) -> None:
    """Delete an uploaded document from local storage/MinIO and resync vector index."""
    upload_dir = Path(settings.LOCAL_UPLOAD_DIR)
    local_path = upload_dir / filename

    if not local_path.exists() or not local_path.is_file():
        raise FileNotFoundError(f"Document {filename} not found.")

    document_path = str(local_path.resolve())

    # Remove local file
    try:
        local_path.unlink()
        logger.info("Deleted local file: %s", local_path)
    except Exception as exc:
        logger.error("Failed to delete local file %s: %s", local_path, exc)
        raise

    # Attempt to remove from MinIO
    from app.storage.minio_client import delete_file as minio_delete
    try:
        minio_delete(filename)
        logger.info("Deleted MinIO file: %s", filename)
    except Exception as exc:
        logger.warning("MinIO deletion unavailable for %s: %s", filename, exc)

    try:
        deleted_chunk_count = delete_document_chunks(document_path)
        logger.info("Deleted %s KB chunks for %s", deleted_chunk_count, filename)
        save_policy_index_state(build_policy_index_state())
    except Exception as exc:
        logger.warning("Incremental KB deletion failed for %s: %s", filename, exc)
        try:
            ensure_policy_index_synced(force=True)
        except Exception as resync_exc:
            logger.error("Failed to rebuild index after deleting %s: %s", filename, resync_exc)
            raise


def ingest_all_from_directory(directory: str) -> dict:
    """Ingest all .docx files from a directory. Returns summary."""
    results = {}
    for filename in os.listdir(directory):
        if filename.endswith(".docx"):
            file_path = os.path.join(directory, filename)
            count = ingest_document(file_path, filename)
            results[filename] = count
    return results
