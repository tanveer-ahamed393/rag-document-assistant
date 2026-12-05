from app.rag import split_into_chunks

def test_empty_text_returns_no_chunks():
    assert split_into_chunks("") == []

def test_long_text_is_split():
    text = "word " * 500
    chunks = split_into_chunks(text, chunk_size=100, overlap=20)
    assert len(chunks) > 1
    assert all(chunks)
