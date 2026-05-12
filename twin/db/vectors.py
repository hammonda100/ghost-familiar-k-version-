import os
from pathlib import Path
from typing import List, Dict, Any, Optional

from sentence_transformers import SentenceTransformer

TWIN_DIR = Path.home() / ".twin"
CHROMA_DIR = TWIN_DIR / "chroma"

_model: Optional[SentenceTransformer] = None
_client: Optional[Any] = None
_collection: Optional[Any] = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


def _get_collection():
    global _client, _collection
    if _collection is None:
        import chromadb
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        _collection = _client.get_or_create_collection("twin_memory")
    return _collection


def embed(text: str) -> List[float]:
    model = _get_model()
    return model.encode(text).tolist()


def add_document(
    doc_id: str,
    text: str,
    metadata: Optional[Dict[str, Any]] = None
) -> None:
    collection = _get_collection()
    embedding = embed(text)
    collection.add(
        ids=[doc_id],
        documents=[text],
        embeddings=[embedding],
        metadatas=[metadata or {}]
    )


def search(query: str, top_k: int = 5) -> List[Dict[str, Any]]:
    collection = _get_collection()
    embedding = embed(query)
    results = collection.query(
        query_embeddings=[embedding],
        n_results=top_k
    )
    output = []
    for i in range(len(results["ids"][0])):
        output.append({
            "id": results["ids"][0][i],
            "text": results["documents"][0][i],
            "metadata": results["metadatas"][0][i],
            "distance": results["distances"][0][i] if results["distances"] else None
        })
    return output


def delete_document(doc_id: str) -> None:
    collection = _get_collection()
    collection.delete(ids=[doc_id])


def count() -> int:
    collection = _get_collection()
    return collection.count()
