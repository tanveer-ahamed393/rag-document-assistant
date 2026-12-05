# DocuMind — RAG Document Assistant

A portfolio-ready Retrieval-Augmented Generation (RAG) application. Upload text-based PDFs, ask questions in natural language, and receive answers grounded in retrieved document passages with filename/page references.

## Features

- PDF upload and text extraction
- Text chunking with overlap
- Gemini embedding generation (or any OpenAI-compatible provider)
- Persistent local storage with SQLite
- Semantic retrieval using cosine similarity
- LLM answers grounded in retrieved context
- Source references with filename, page number, relevance score, and excerpt
- Document listing and deletion
- FastAPI backend and responsive browser UI
- API documentation at `/docs`

## Architecture

```text
PDF upload
   |
   v
PDF text extraction (pypdf)
   |
   v
Chunking (900 characters, 150 overlap)
   |
   v
Gemini embeddings (gemini-embedding-001)
   |
   v
SQLite stores chunks + vectors
   |
User question
   |
   v
Question embedding
   |
   v
Cosine-similarity retrieval (top 5 chunks)
   |
   v
Retrieved context + question
   |
   v
Chat model (gemini-3.5-flash-lite)
   |
   v
Answer + source references
```

## Requirements

- Python 3.10+
- A free Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey) (or an OpenAI API key)
- Internet connection for API requests

> API usage may incur charges. Check your provider's pricing and usage limits. Never commit your real API key to GitHub.

## Run locally

### 1. Download and extract the ZIP

Open a terminal in the extracted `rag-document-assistant` folder.

### 2. Create a virtual environment

Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure your API key

Copy `.env.example` to `.env`.

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

macOS/Linux:

```bash
cp .env.example .env
```

Open `.env` and replace `your_gemini_api_key_here` with your own Gemini API key from Google AI Studio (or set `OPENAI_API_KEY` and clear `LLM_BASE_URL` to use OpenAI).

### 5. Start the server

```bash
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000** in your browser.

API docs: **http://127.0.0.1:8000/docs**

## How to use

1. Open the app in your browser.
2. Upload a text-based PDF (up to 20 MB by default).
3. Wait for indexing to finish.
4. Ask questions about the uploaded documents.
5. Review the answer and its source excerpts.
6. Delete documents from the left panel when no longer needed.

## Project structure

```text
rag-document-assistant/
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── database.py
│   ├── main.py
│   ├── rag.py
│   └── static/
│       ├── app.js
│       ├── index.html
│       └── styles.css
├── tests/
├── .env.example
├── .gitignore
├── README.md
└── requirements.txt
```

## Important limitations

- This starter uses text extraction, not OCR. Scanned/image-only PDFs will need an OCR step (for example, Tesseract or a document AI service).
- Embeddings and answer generation require an API key and internet access.
- This version stores vectors in SQLite and computes cosine similarity in Python. That is intentionally simple for learning; for a larger corpus, consider PostgreSQL + pgvector, Qdrant, or another vector database.
- The current retrieval is basic top-k semantic search. Hybrid search, reranking, metadata filters, and evaluation are good next improvements.
- Do not upload confidential documents unless you understand the data handling policies of the API provider you use.

## Suggested improvements

1. Add automated tests for chunking, retrieval, and API routes.
2. Add OCR for scanned PDFs.
3. Add hybrid retrieval (BM25 + vector search).
4. Add a reranker and tune chunk size/overlap.
5. Evaluate retrieval and answer quality with a curated question/answer dataset and RAGAS or DeepEval.
6. Add authentication and per-user document isolation before deploying publicly.
7. Add Docker, CI, logging, rate limits, and deployment configuration.

## GitHub upload

The ZIP is structured as a repository root. To publish it:

```bash
git init
git add .
git commit -m "Build DocuMind RAG document assistant"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

Before pushing, confirm that `.env` is not present and that your real API key is not in any file.

## License

MIT — see `LICENSE`.
