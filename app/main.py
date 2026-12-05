from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from app.config import APP_NAME, MAX_FILE_SIZE_MB
from app.database import initialize_database, list_documents, delete_document
from app.rag import ingest_pdf, answer_question

@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_database()
    yield

app = FastAPI(title=APP_NAME, version="1.0.0", lifespan=lifespan)
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/", response_class=HTMLResponse)
def home():
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")

@app.get("/api/health")
def health():
    return {"status": "ok", "app": APP_NAME, "max_file_size_mb": MAX_FILE_SIZE_MB}

@app.get("/api/documents")
def documents():
    return {"documents": list_documents()}

async def _read_bounded_upload(file: UploadFile, max_bytes: int) -> bytes:
    """Read upload in chunks so oversized files fail without buffering unbounded memory."""
    chunks = []
    total = 0
    while chunk := await file.read(1024 * 1024):
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(status_code=413, detail=f"File exceeds {MAX_FILE_SIZE_MB} MB.")
        chunks.append(chunk)
    return b"".join(chunks)

@app.post("/api/documents")
async def upload_document(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file.")
    contents = await _read_bounded_upload(file, MAX_FILE_SIZE_MB * 1024 * 1024)
    if not contents:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    try:
        result = ingest_pdf(file.filename, contents)
        return {"message": "PDF indexed successfully.", **result}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not process PDF: {exc}")

class QuestionRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)

@app.post("/api/chat")
def chat(payload: QuestionRequest):
    try:
        return answer_question(payload.question.strip())
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not generate an answer: {exc}")

@app.delete("/api/documents/{document_id}")
def remove_document(document_id: int):
    if not delete_document(document_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"message": "Document deleted."}
