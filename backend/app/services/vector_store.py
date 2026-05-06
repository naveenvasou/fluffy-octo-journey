"""
ChromaDB wrapper for Tally master embeddings.
Each CA gets their own collection, isolating item masters per firm.
"""
import chromadb
from chromadb.utils import embedding_functions
from typing import List, Optional
import structlog

from app.core.config import settings

log = structlog.get_logger()

_client: Optional[chromadb.PersistentClient] = None
_ef = embedding_functions.DefaultEmbeddingFunction()  # all-MiniLM-L6-v2


def get_chroma_client() -> chromadb.PersistentClient:
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIR)
    return _client


def _collection_name(ca_id: str, master_type: str) -> str:
    safe = ca_id.replace("-", "_").replace(" ", "_").lower()
    return f"{safe}_{master_type}"


def upsert_masters(ca_id: str, master_type: str, masters: List[dict]) -> int:
    """
    Upsert Tally masters into ChromaDB.
    Each master: {"id": str, "name": str, "alias": str|None, "hsn_code": str|None, "unit": str|None}
    Returns count of upserted items.
    """
    if not masters:
        return 0

    client = get_chroma_client()
    collection = client.get_or_create_collection(
        name=_collection_name(ca_id, master_type),
        embedding_function=_ef,
        metadata={"hnsw:space": "cosine"},
    )

    ids, documents, metadatas = [], [], []
    for m in masters:
        doc_id = f"{ca_id}_{master_type}_{m['id']}"
        # Build a rich text document for embedding: combines name + alias + HSN for better matching
        text_parts = [m["name"]]
        if m.get("alias"):
            text_parts.append(m["alias"])
        if m.get("hsn_code"):
            text_parts.append(f"HSN:{m['hsn_code']}")
        if m.get("unit"):
            text_parts.append(m["unit"])

        ids.append(doc_id)
        documents.append(" | ".join(text_parts))
        metadatas.append({
            "tally_id": m["id"],
            "name": m["name"],
            "alias": m.get("alias") or "",
            "hsn_code": m.get("hsn_code") or "",
            "unit": m.get("unit") or "",
            "gst_rate": str(m.get("gst_rate") or ""),
            "master_type": master_type,
        })

    collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
    log.info("masters_upserted", ca_id=ca_id, master_type=master_type, count=len(ids))
    return len(ids)


def query_masters(
    ca_id: str,
    master_type: str,
    query_text: str,
    top_k: int = None,
) -> List[dict]:
    """
    Find the closest matching Tally masters for a raw item description.
    Returns list of matches sorted by relevance: [{name, tally_id, confidence, metadata}]
    """
    top_k = top_k or settings.MATCH_TOP_K
    client = get_chroma_client()
    col_name = _collection_name(ca_id, master_type)

    try:
        collection = client.get_collection(name=col_name, embedding_function=_ef)
    except Exception:
        log.warning("collection_not_found", ca_id=ca_id, master_type=master_type)
        return []

    results = collection.query(
        query_texts=[query_text],
        n_results=min(top_k, collection.count()),
        include=["metadatas", "distances", "documents"],
    )

    matches = []
    if results and results["ids"] and results["ids"][0]:
        for i, doc_id in enumerate(results["ids"][0]):
            distance = results["distances"][0][i]
            # ChromaDB cosine distance: 0 = identical, 2 = opposite
            # Convert to confidence score [0, 1]
            confidence = 1.0 - (distance / 2.0)
            meta = results["metadatas"][0][i]
            matches.append({
                "doc_id": doc_id,
                "tally_id": meta["tally_id"],
                "name": meta["name"],
                "alias": meta.get("alias"),
                "hsn_code": meta.get("hsn_code"),
                "unit": meta.get("unit"),
                "gst_rate": meta.get("gst_rate"),
                "confidence": round(confidence, 4),
            })

    return sorted(matches, key=lambda x: x["confidence"], reverse=True)


def delete_ca_collection(ca_id: str, master_type: str):
    client = get_chroma_client()
    try:
        client.delete_collection(_collection_name(ca_id, master_type))
    except Exception:
        pass


def collection_count(ca_id: str, master_type: str) -> int:
    client = get_chroma_client()
    try:
        col = client.get_collection(_collection_name(ca_id, master_type), embedding_function=_ef)
        return col.count()
    except Exception:
        return 0
