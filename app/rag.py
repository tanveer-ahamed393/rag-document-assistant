import math
from pypdf import PdfReader
from openai import OpenAI
from app import config
from app.database import add_document, get_all_chunks

def get_client():
    api_key = config.API_KEY
    if not api_key or api_key.startswith("your_"):
        raise RuntimeError(
            "API key is missing. Add GEMINI_API_KEY (or OPENAI_API_KEY) to the .env file and restart the app."
        )
    client_kwargs = {"api_key": api_key}
    if config.LLM_BASE_URL:
        client_kwargs["base_url"] = config.LLM_BASE_URL
    return OpenAI(**client_kwargs)

def extract_pdf_pages(file_bytes):
    import io
    reader = PdfReader(io.BytesIO(file_bytes))
    pages = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            pages.append({"page_number": page_number, "text": text})
    if not pages:
        raise ValueError("No readable text was found. This may be a scanned PDF; OCR is not included.")
    return pages

def split_into_chunks(text, chunk_size=900, overlap=150):
    text = " ".join(text.split())
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start, end)
            if boundary > start + chunk_size // 2:
                end = boundary
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks

def ingest_pdf(filename, file_bytes):
    pages = extract_pdf_pages(file_bytes)
    raw_chunks = []
    for page in pages:
        for index, chunk in enumerate(split_into_chunks(page["text"])):
            raw_chunks.append({
                "page_number": page["page_number"],
                "chunk_index": index,
                "content": chunk,
            })
    if not raw_chunks:
        raise ValueError("The PDF did not contain any text to index.")

    client = get_client()
    # Embed in batches to avoid sending an excessively large request.
    for start in range(0, len(raw_chunks), 64):
        batch = raw_chunks[start:start + 64]
        response = client.embeddings.create(
            model=config.EMBEDDING_MODEL,
            input=[item["content"] for item in batch],
        )
        for item, result in zip(batch, response.data):
            item["embedding"] = result.embedding

    document_id = add_document(filename, raw_chunks)
    return {"document_id": document_id, "chunks_created": len(raw_chunks)}

def cosine_similarity(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if not norm_a or not norm_b:
        return 0.0
    return dot / (norm_a * norm_b)

def retrieve(question, top_k=5):
    chunks = get_all_chunks()
    if not chunks:
        return []

    client = get_client()
    query_response = client.embeddings.create(model=config.EMBEDDING_MODEL, input=question)
    query_embedding = query_response.data[0].embedding

    scored = []
    for chunk in chunks:
        score = cosine_similarity(query_embedding, chunk["embedding"])
        scored.append((score, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        {**chunk, "score": score}
        for score, chunk in scored[:top_k]
    ]

def answer_question(question):
    matches = retrieve(question)
    if not matches:
        return {
            "answer": "I don't have any indexed documents yet. Upload a text-based PDF first.",
            "sources": [],
        }

    context_parts = []
    sources = []
    for index, item in enumerate(matches, start=1):
        label = f"[Source {index}: {item['filename']}, page {item['page_number']}]"
        context_parts.append(f"{label}\n{item['content']}")
        sources.append({
            "filename": item["filename"],
            "page_number": item["page_number"],
            "score": round(item["score"], 4),
            "excerpt": item["content"][:280] + ("…" if len(item["content"]) > 280 else ""),
        })

    context = "\n\n".join(context_parts)
    response = get_client().chat.completions.create(
        model=config.CHAT_MODEL,
        temperature=0.2,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a careful document question-answering assistant. "
                    "Answer using only the supplied context. If the context does not "
                    "contain the answer, say you could not find it in the uploaded documents. "
                    "Do not invent facts. Cite supporting sources using [Source N]."
                ),
            },
            {
                "role": "user",
                "content": f"QUESTION:\n{question}\n\nDOCUMENT CONTEXT:\n{context}",
            },
        ],
    )
    return {"answer": response.choices[0].message.content, "sources": sources}
