import pytest
from src.app.models.document import Chunk, Document
from src.app.models.enums import DocumentStatus
from src.app.services.ingestion.pipeline import IngestionPipeline
from src.app.services.rag.chroma_store import ChromaVectorStore, get_chroma_store
from src.app.services.rag.llm import MockLLMProvider
from src.app.services.rag.qa_service import QAService
from src.app.services.rag.retrieval import SimilaritySearchResult


class TestChromaAndRAGIntegration:
    """Integration tests verifying document ingestion, ChromaDB vector indexing, and RAG retrieval."""

    def test_chroma_store_upsert_and_similarity_query(self):
        """Validates ChromaDB vector store upsert and semantic query search."""
        chroma = ChromaVectorStore(collection_name="test_chunks", in_memory=True)

        chunk_ids = ["c1", "c2", "c3"]
        documents = [
            "Revenue grew by 24% year over year in fiscal year 2026.",
            "The AST SQL validator blocks all unauthorized SQL mutations.",
            "Kubernetes clusters represent the largest infrastructure cost item.",
        ]
        metadatas = [
            {"filename": "financial_report.pdf", "page_number": 1, "section_title": "Summary"},
            {"filename": "architecture.docx", "page_number": 2, "section_title": "Security"},
            {"filename": "infra_costs.csv", "page_number": 1, "section_title": "Costs"},
        ]

        # Explicit dummy 384-d normalized vectors for deterministic test
        embeddings = [
            [0.1] * 384,
            [0.2] * 384,
            [0.3] * 384,
        ]

        chroma.add_chunks(chunk_ids, documents, metadatas, embeddings=embeddings)

        # Query vector search
        results = chroma.query(
            query_text="What was the revenue growth?",
            top_k=2,
            similarity_threshold=0.0,
        )
        assert len(results) > 0
        assert isinstance(results[0], SimilaritySearchResult)
        assert results[0].filename in ["financial_report.pdf", "architecture.docx", "infra_costs.csv"]

    def test_ingestion_to_chroma_sync(self, db_session, sample_pdf_bytes):
        """Ingests document via pipeline and syncs chunks to ChromaDB vector store."""
        pipeline = IngestionPipeline(db_session)
        doc, job, _ = pipeline.process_file("annual_report_sync.pdf", sample_pdf_bytes)

        assert doc.status == DocumentStatus.COMPLETED
        chunks = db_session.query(Chunk).filter(Chunk.document_id == doc.id).all()
        assert len(chunks) > 0

        # Sync to in-memory ChromaDB
        chroma = ChromaVectorStore(collection_name="test_sync", in_memory=True)
        chunk_ids = [c.id for c in chunks]
        docs = [c.content for c in chunks]
        metas = [c.chunk_metadata or {} for c in chunks]
        embs = [c.embedding for c in chunks]

        chroma.add_chunks(chunk_ids, docs, metas, embeddings=embs)

        # Verify collection count in ChromaDB
        assert chroma.collection.count() == len(chunks)

        # Query from Chroma
        res = chroma.query("What was the annual revenue?", top_k=3, similarity_threshold=0.0)
        assert len(res) > 0
        assert res[0].filename == "annual_report_sync.pdf"
