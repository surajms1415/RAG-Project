import pytest
from unittest.mock import patch
from fastapi import status

from src.app.services.rag.llm import MockLLMProvider


class TestFastAPIEndpoints:
    """API contract and functional tests for existing FastAPI routes."""

    def test_health_endpoint(self, client):
        """GET /health reports healthy status and dependency latency."""
        res = client.get("/health")
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["status"] == "healthy"
        assert "database" in data["dependencies"]

    def test_analytics_schema_endpoint(self, client):
        """GET /api/v1/analytics/schema returns approved tables list."""
        res = client.get("/api/v1/analytics/schema")
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert "customers" in data["approved_tables"]
        assert "orders" in data["approved_tables"]

    def test_rag_query_endpoint(self, client, db_session, sample_pdf_bytes):
        """POST /api/v1/rag/query executes grounded retrieval."""
        from src.app.services.ingestion.pipeline import IngestionPipeline

        pipeline = IngestionPipeline(db_session)
        pipeline.process_file("quarterly_2026.pdf", sample_pdf_bytes)

        with patch("src.app.services.rag.qa_service.get_llm_provider", return_value=MockLLMProvider()):
            res = client.post(
                "/api/v1/rag/query",
                json={"question": "What is the revenue growth?", "top_k": 3},
            )
            assert res.status_code == status.HTTP_200_OK
            data = res.json()
            assert "answer" in data
            assert isinstance(data["citations"], list)

    def test_analytics_query_endpoint(self, client):
        """POST /api/v1/analytics/query executes safe SQL generation."""
        res = client.post(
            "/api/v1/analytics/query",
            json={"question": "What are the top 3 best-selling products by revenue?"},
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert "sql_query" in data
        assert "rows" in data
        assert "explanation" in data

    def test_unified_query_router_endpoint(self, client):
        """POST /api/v1/query routes business inquiry to SQL analytics."""
        res = client.post(
            "/api/v1/query",
            json={"question": "Show total sales by customer"},
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["route_used"] == "structured_analytics"
