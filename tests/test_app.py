from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from app import config, database, main, rag


def make_minimal_pdf(text: str) -> bytes:
    """Create a valid single-page uncompressed PDF containing ASCII text."""
    stream_content = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        b"4 0 obj\n<< /Length "
        + str(len(stream_content)).encode("ascii")
        + b" >>\nstream\n"
        + stream_content
        + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    body = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objects:
        offsets.append(len(body))
        body.extend(obj)
    xref_pos = len(body)
    body.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets:
        body.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    body.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(body)


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_rag.db"
    monkeypatch.setattr(config, "DATABASE_PATH", str(db_file))
    database.initialize_database()
    return db_file


def test_database_crud_and_connection_closing(isolated_db):
    doc_id = database.add_document(
        "notes.pdf",
        [{"page_number": 1, "chunk_index": 0, "content": "hello", "embedding": [1.0, 0.0]}],
    )
    docs = database.list_documents()
    assert len(docs) == 1
    assert docs[0]["id"] == doc_id
    assert docs[0]["chunk_count"] == 1

    chunks = database.get_all_chunks()
    assert len(chunks) == 1
    assert chunks[0]["embedding"] == [1.0, 0.0]

    assert database.delete_document(doc_id) is True
    assert database.delete_document(doc_id) is False
    assert database.get_all_chunks() == []

    # Verify connections are closed cleanly on Windows (file is not locked).
    isolated_db.unlink()
    assert not isolated_db.exists()


def test_cosine_similarity():
    assert rag.cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert rag.cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)
    assert rag.cosine_similarity([0.0, 0.0], [1.0, 0.0]) == 0.0


def test_get_client_uses_gemini_base_url(monkeypatch):
    monkeypatch.setattr(config, "API_KEY", "test-gemini-key")
    monkeypatch.setattr(config, "LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
    with patch("app.rag.OpenAI") as mock_openai:
        rag.get_client()
        mock_openai.assert_called_once_with(
            api_key="test-gemini-key",
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        )


def test_get_client_rejects_placeholder_key(monkeypatch):
    monkeypatch.setattr(config, "API_KEY", "your_gemini_api_key_here")
    with pytest.raises(RuntimeError, match="API key is missing"):
        rag.get_client()


def test_empty_db_chat_returns_prompt_without_calling_api(isolated_db, monkeypatch):
    monkeypatch.setattr(config, "API_KEY", "")
    with TestClient(main.app) as client:
        res = client.post("/api/chat", json={"question": "What is inside?"})
        assert res.status_code == 200
        assert "Upload a text-based PDF first" in res.json()["answer"]
        assert res.json()["sources"] == []


def test_api_upload_chat_and_delete_flow(isolated_db):
    pdf_bytes = make_minimal_pdf("DocuMind uses Gemini embeddings and local SQLite.")

    mock_client = MagicMock()
    emb_item = MagicMock()
    emb_item.embedding = [0.2, 0.4, 0.8]
    emb_resp = MagicMock()
    emb_resp.data = [emb_item]
    mock_client.embeddings.create.return_value = emb_resp

    chat_choice = MagicMock()
    chat_choice.message.content = "It uses Gemini embeddings and SQLite [Source 1]."
    chat_resp = MagicMock()
    chat_resp.choices = [chat_choice]
    mock_client.chat.completions.create.return_value = chat_resp

    with patch("app.rag.get_client", return_value=mock_client):
        with TestClient(main.app) as client:
            health = client.get("/api/health")
            assert health.status_code == 200
            assert health.json()["status"] == "ok"

            bad_type = client.post(
                "/api/documents",
                files={"file": ("notes.txt", b"hello", "text/plain")},
            )
            assert bad_type.status_code == 400

            empty_pdf = client.post(
                "/api/documents",
                files={"file": ("empty.pdf", b"", "application/pdf")},
            )
            assert empty_pdf.status_code == 400

            uploaded = client.post(
                "/api/documents",
                files={"file": ("guide.pdf", pdf_bytes, "application/pdf")},
            )
            assert uploaded.status_code == 200
            doc_id = uploaded.json()["document_id"]

            listed = client.get("/api/documents")
            assert listed.status_code == 200
            assert len(listed.json()["documents"]) == 1

            chatted = client.post("/api/chat", json={"question": "How does DocuMind work?"})
            assert chatted.status_code == 200
            payload = chatted.json()
            assert "Gemini embeddings" in payload["answer"]
            assert payload["sources"][0]["filename"] == "guide.pdf"

            deleted = client.delete(f"/api/documents/{doc_id}")
            assert deleted.status_code == 200
            assert client.delete(f"/api/documents/{doc_id}").status_code == 404
