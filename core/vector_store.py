"""Meeting-specific vector indexes. Persistence must be explicitly requested."""
from uuid import uuid4
from core.timeline import Segment, stamp_range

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


def build_vector_store(transcript: str, *, segments: list[Segment] | None = None, persist_directory: str | None = None) -> Chroma:
    """Use a unique collection per transcript; default to an in-memory index."""
    if not transcript.strip():
        raise ValueError("Cannot index an empty meeting transcript.")
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    docs = []
    if segments is not None:
        # Group adjacent source windows without inventing finer timing.
        grouped = []
        for segment in segments:
            if grouped and sum(len(x.text) + 1 for x in grouped[-1]) + len(segment.text) < 500 and segment.start - grouped[-1][-1].end <= 5:
                grouped[-1].append(segment)
            else:
                grouped.append([segment])
        for group in grouped:
            text = " ".join(segment.text for segment in group)
            for chunk in splitter.split_text(text):
                docs.append(Document(page_content=chunk, metadata={
                    "chunk_index": len(docs),
                    "start_seconds": group[0].start,
                    "end_seconds": max(segment.end for segment in group),
                    "source_range": stamp_range(group[0].start, max(segment.end for segment in group)),
                }))
    else:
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
