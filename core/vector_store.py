"""Meeting-specific vector indexes. Persistence must be explicitly requested."""
from uuid import uuid4

from langchain_chroma import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

EMBEDDING_MODEL = "all-MiniLM-L6-v2"


def get_embeddings():
    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
    )


def build_vector_store(transcript: str, *, persist_directory: str | None = None) -> Chroma:
    """Use a unique collection per transcript; default to an in-memory index."""
    if not transcript.strip():
        raise ValueError("Cannot index an empty meeting transcript.")
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    docs = [
        Document(page_content=chunk, metadata={"chunk_index": i})
        for i, chunk in enumerate(splitter.split_text(transcript))
    ]
    return Chroma.from_documents(
        documents=docs,
        embedding=get_embeddings(),
        collection_name=f"meeting_{uuid4().hex}",
        persist_directory=persist_directory,
    )


def load_vector_store(*, collection_name: str, persist_directory: str) -> Chroma:
    """Restore a specific opted-in index, never a shared default collection."""
    if not collection_name.startswith("meeting_") or not persist_directory:
        raise ValueError("Specify a meeting collection and persistence directory.")
    return Chroma(
        collection_name=collection_name,
        embedding_function=get_embeddings(),
        persist_directory=persist_directory,
        create_collection_if_not_exists=False,
    )


def get_retriever(vector_store: Chroma, k: int = 4):
    return vector_store.as_retriever(
        search_type="similarity", search_kwargs={"k": k}
    )
