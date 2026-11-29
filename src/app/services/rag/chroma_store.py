import logging
import os
from typing import Any, Dict, List, Optional
import numpy as np

from src.app.core.config import get_settings
from src.app.services.rag.embeddings import get_embedding_service
from src.app.services.rag.retrieval import SimilaritySearchResult

logger = logging.getLogger(__name__)
settings = get_settings()

CHROMA_PERSIST_DIRECTORY = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
CHROMA_COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "document_chunks")


class ChromaVectorStore:
    """ChromaDB vector store adapter for embedding storage and similarity retrieval."""

    def __init__(
        self,
        persist_directory: Optional[str] = None,
        collection_name: Optional[str] = None,
        in_memory: bool = False,
    ):
        self.persist_directory = persist_directory or CHROMA_PERSIST_DIRECTORY
        self.collection_name = collection_name or CHROMA_COLLECTION_NAME
        self.in_memory = in_memory
        self._client = None
        self._collection = None

    @property
    def client(self):
        if self._client is None:
            try:
                import chromadb
                from chromadb.config import Settings as ChromaSettings

                if self.in_memory:
                    self._client = chromadb.EphemeralClient()
                else:
                    os.makedirs(self.persist_directory, exist_ok=True)
                    self._client = chromadb.PersistentClient(
                        path=self.persist_directory,
                        settings=ChromaSettings(anonymized_telemetry=False),
                    )
            except Exception as e:
                logger.error(f"Failed to initialize ChromaDB client: {e}")
                raise
        return self._client

    @property
    def collection(self):
        if self._collection is None:
            self._collection = self.client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        return self._collection

    def add_chunks(
        self,
        chunk_ids: List[str],
        documents: List[str],
        metadatas: List[Dict[str, Any]],
        embeddings: Optional[List[List[float]]] = None,
    ) -> None:
        """Stores chunk contents, metadatas, and dense embeddings in ChromaDB."""
        if not chunk_ids:
            return

        # Ensure embeddings exist
        if embeddings is None or any(e is None for e in embeddings):
            embedder = get_embedding_service()
            embeddings = embedder.embed_batch(documents)

        # Sanitize metadata values for ChromaDB (no None or nested objects)
        clean_metadatas = []
        for m in metadatas:
            clean_m = {}
            for k, v in m.items():
                if v is None:
                    clean_m[k] = ""
                elif isinstance(v, (str, int, float, bool)):
                    clean_m[k] = v
                else:
                    clean_m[k] = str(v)
            clean_metadatas.append(clean_m)

        self.collection.upsert(
            ids=chunk_ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=clean_metadatas,
        )
        logger.info(f"Upserted {len(chunk_ids)} chunks into ChromaDB collection '{self.collection_name}'")

    def delete_document(self, document_id: str) -> bool:
        """Deletes all chunks associated with a specific document from ChromaDB."""
        try:
            self.collection.delete(where={"document_id": document_id})
            logger.info(f"Deleted vector chunks for document_id '{document_id}' from ChromaDB.")
            return True
        except Exception as e:
            logger.warning(f"Could not delete vector chunks for document_id '{document_id}': {e}")
            return False

    def clear_collection(self) -> bool:
        """Deletes all items in the ChromaDB collection."""
        try:
            self.client.delete_collection(self.collection_name)
            self._collection = None
            logger.info(f"Cleared ChromaDB collection '{self.collection_name}'")
            return True
        except Exception as e:
            logger.warning(f"Failed to clear ChromaDB collection '{self.collection_name}': {e}")
            return False

    def query(
        self,
        query_text: str,
        top_k: int = 4,
        similarity_threshold: float = 0.30,
        where_filter: Optional[Dict[str, Any]] = None,
    ) -> List[SimilaritySearchResult]:
        """Performs vector similarity search in ChromaDB and returns standard SimilaritySearchResult objects."""
        if not query_text or not query_text.strip():
            return []

        embedder = get_embedding_service()
        query_vector = embedder.embed_text(query_text.strip())

        kwargs: Dict[str, Any] = {
            "query_embeddings": [query_vector],
            "n_results": top_k,
        }
        if where_filter:
            kwargs["where"] = where_filter

        raw_results = self.collection.query(**kwargs)
        results: List[SimilaritySearchResult] = []

        if not raw_results or not raw_results.get("ids") or not raw_results["ids"][0]:
            return []

        ids = raw_results["ids"][0]
        docs = raw_results["documents"][0]
        metadatas = raw_results["metadatas"][0]
        distances = raw_results["distances"][0] if raw_results.get("distances") else [0.0] * len(ids)

        for i, chunk_id in enumerate(ids):
            # Chroma with cosine distance returns distance d = 1 - cosine_similarity
            cos_sim = 1.0 - float(distances[i]) if distances else 1.0
            if cos_sim < similarity_threshold:
                continue

            meta = metadatas[i] or {}
            page_num = meta.get("page_number")
            if page_num is not None and str(page_num).isdigit():
                page_num = int(page_num)
            else:
                page_num = None

            results.append(
                SimilaritySearchResult(
                    chunk_id=chunk_id,
                    document_id=meta.get("document_id", ""),
                    filename=meta.get("filename", "unknown_doc"),
                    content=docs[i],
                    page_number=page_num,
                    section_title=meta.get("section_title") or None,
                    similarity_score=round(cos_sim, 4),
                    metadata=meta,
                )
            )

        results.sort(key=lambda x: x.similarity_score, reverse=True)
        return results


_default_chroma_store: Optional[ChromaVectorStore] = None


def get_chroma_store(in_memory: bool = False) -> ChromaVectorStore:
    """Returns singleton instance of ChromaVectorStore."""
    global _default_chroma_store
    if _default_chroma_store is None:
        _default_chroma_store = ChromaVectorStore(in_memory=in_memory)
    return _default_chroma_store
