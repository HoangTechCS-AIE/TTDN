import json
from pathlib import Path
import sys
from types import ModuleType

import pytest

fake_text_splitters = ModuleType("langchain_text_splitters")


class _RecursiveCharacterTextSplitter:
    def __init__(self, *args, **kwargs):
        pass

    def split_text(self, text):
        return [text]


fake_text_splitters.RecursiveCharacterTextSplitter = _RecursiveCharacterTextSplitter
sys.modules.setdefault("langchain_text_splitters", fake_text_splitters)

from app.services import ingest_service
from app.storage import minio_client


class FakeCollection:
    def __init__(self):
        self.rows: dict[str, dict] = {}

    def count(self) -> int:
        return len(self.rows)

    def get(self, where=None):
        if where and "path" in where:
            ids = [
                chunk_id
                for chunk_id, row in self.rows.items()
                if row["metadata"].get("path") == where["path"]
            ]
        else:
            ids = list(self.rows.keys())
        return {"ids": ids}


class FakeVectorStore:
    def __init__(self):
        self._collection = FakeCollection()

    def add_texts(self, texts, metadatas, ids):
        for text, metadata, chunk_id in zip(texts, metadatas, ids):
            self._collection.rows[chunk_id] = {
                "text": text,
                "metadata": metadata,
            }

    def delete(self, ids=None):
        for chunk_id in ids or []:
            self._collection.rows.pop(chunk_id, None)

    def delete_collection(self):
        self._collection.rows.clear()


@pytest.fixture
def document_dirs(tmp_path, monkeypatch):
    public_dir = tmp_path / "publics"
    upload_dir = tmp_path / "uploads"
    chroma_dir = tmp_path / "chroma"
    public_dir.mkdir()
    upload_dir.mkdir()
    chroma_dir.mkdir()

    monkeypatch.setattr(ingest_service.settings, "PUBLIC_DOCUMENTS_DIR", str(public_dir))
    monkeypatch.setattr(ingest_service.settings, "LOCAL_UPLOAD_DIR", str(upload_dir))
    monkeypatch.setattr(ingest_service.settings, "CHROMA_PERSIST_DIR", str(chroma_dir))

    return {
        "public_dir": public_dir,
        "upload_dir": upload_dir,
        "chroma_dir": chroma_dir,
    }


def test_ingest_document_indexes_uploaded_chunks_and_updates_manifest(document_dirs, monkeypatch):
    vectorstore = FakeVectorStore()
    monkeypatch.setattr(ingest_service, "get_vectorstore", lambda: vectorstore)
    monkeypatch.setattr(ingest_service, "parse_docx", lambda *_: "ignored")
    monkeypatch.setattr(
        ingest_service,
        "chunk_text",
        lambda text, source_name: [
            {"text": "chunk-one", "metadata": {"source": source_name, "chunk_index": 0}},
            {"text": "chunk-two", "metadata": {"source": source_name, "chunk_index": 1}},
        ],
    )

    document_path = document_dirs["upload_dir"] / "policy.docx"
    document_path.write_bytes(b"placeholder")

    chunk_count = ingest_service.ingest_document(str(document_path), document_path.name)

    assert chunk_count == 2

    resolved_path = str(document_path.resolve())
    expected_ids = {
        f"{resolved_path}::chunk::0",
        f"{resolved_path}::chunk::1",
    }
    assert set(vectorstore._collection.rows.keys()) == expected_ids
    assert vectorstore._collection.rows[f"{resolved_path}::chunk::0"]["metadata"] == {
        "source": "policy.docx",
        "chunk_index": 0,
        "path": resolved_path,
        "document_name": "policy",
    }

    state_path = Path(ingest_service.settings.CHROMA_PERSIST_DIR) / "policy_index_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert state["files"] == [
        {
            "path": resolved_path,
            "name": "policy.docx",
            "size_bytes": document_path.stat().st_size,
            "modified_at_ns": document_path.stat().st_mtime_ns,
        }
    ]


def test_delete_document_file_removes_minio_object_and_kb_chunks(document_dirs, monkeypatch):
    vectorstore = FakeVectorStore()
    monkeypatch.setattr(ingest_service, "get_vectorstore", lambda: vectorstore)

    uploaded_document = document_dirs["upload_dir"] / "policy.docx"
    uploaded_document.write_bytes(b"placeholder")
    resolved_path = str(uploaded_document.resolve())
    vectorstore._collection.rows[f"{resolved_path}::chunk::0"] = {
        "text": "chunk-one",
        "metadata": {"path": resolved_path, "source": "policy.docx", "chunk_index": 0},
    }

    other_document = document_dirs["public_dir"] / "handbook.docx"
    other_document.write_bytes(b"bundled")
    other_path = str(other_document.resolve())
    vectorstore._collection.rows[f"{other_path}::chunk::0"] = {
        "text": "other",
        "metadata": {"path": other_path, "source": "handbook.docx", "chunk_index": 0},
    }

    deleted_from_minio: list[str] = []
    monkeypatch.setattr(minio_client, "delete_file", deleted_from_minio.append)

    ingest_service.delete_document_file("policy.docx")

    assert not uploaded_document.exists()
    assert deleted_from_minio == ["policy.docx"]
    assert f"{resolved_path}::chunk::0" not in vectorstore._collection.rows
    assert f"{other_path}::chunk::0" in vectorstore._collection.rows

    state_path = Path(ingest_service.settings.CHROMA_PERSIST_DIR) / "policy_index_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert [entry["name"] for entry in state["files"]] == ["handbook.docx"]
