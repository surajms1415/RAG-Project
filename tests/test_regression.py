import pytest
from src.app.core.exceptions import AppException
from src.app.services.analytics.sql_validator import (
    SQLSecurityError,
    validate_and_sanitize_sql,
)
from src.app.services.rag.llm import MockLLMProvider
from src.app.services.rag.qa_service import INSUFFICIENT_EVIDENCE_PHRASE
from src.app.services.rag.retrieval import cosine_similarity


class TestRegressionSuite:
    """Regression tests verifying that previously working core features remain intact."""

    def test_sql_validator_blocks_mutations(self):
        """Regression: SQL validator must strictly block INSERT, UPDATE, DELETE, DROP."""
        forbidden_queries = [
            "DELETE FROM orders WHERE id = 1",
            "DROP TABLE customers",
            "UPDATE products SET price = 0",
            "INSERT INTO customers (id, name) VALUES ('1', 'Hacker')",
            "ALTER TABLE orders ADD COLUMN hack text",
            "TRUNCATE TABLE order_items",
        ]
        for q in forbidden_queries:
            with pytest.raises(SQLSecurityError):
                validate_and_sanitize_sql(q)

    def test_sql_validator_blocks_unauthorized_tables(self):
        """Regression: Queries referencing tables outside whitelist must be rejected."""
        unauthorized = [
            "SELECT * FROM users",
            "SELECT * FROM sqlite_master",
            "SELECT * FROM information_schema.tables",
            "SELECT * FROM pg_catalog.pg_tables",
            "SELECT * FROM alembic_version",
        ]
        for q in unauthorized:
            with pytest.raises(SQLSecurityError):
                validate_and_sanitize_sql(q)

    def test_sql_validator_blocks_multistatement_injection(self):
        """Regression: Multi-statement chaining via semicolon must be rejected."""
        with pytest.raises(SQLSecurityError):
            validate_and_sanitize_sql("SELECT * FROM customers; DROP TABLE orders;")

    def test_sql_validator_enforces_limit_cap(self):
        """Regression: Large LIMIT clauses must be clamped to max_rows."""
        sanitized = validate_and_sanitize_sql("SELECT name FROM products LIMIT 1000", max_rows=50)
        assert "LIMIT 50" in sanitized

    def test_rag_honest_refusal_on_empty_context(self):
        """Regression: RAG LLM must return exact refusal phrase when context is empty."""
        llm = MockLLMProvider()
        ans = llm.generate_grounded_answer("What is the Q3 projection?", context_blocks=[])
        assert ans == INSUFFICIENT_EVIDENCE_PHRASE

    def test_cosine_similarity_edge_cases(self):
        """Regression: Cosine similarity handles identical, orthogonal, and zero vectors."""
        v1 = [1.0, 0.0, 0.0]
        v2 = [1.0, 0.0, 0.0]
        v3 = [0.0, 1.0, 0.0]
        v_zero = [0.0, 0.0, 0.0]

        assert pytest.approx(cosine_similarity(v1, v2), 0.001) == 1.0
        assert pytest.approx(cosine_similarity(v1, v3), 0.001) == 0.0
        assert cosine_similarity(v1, v_zero) == 0.0
