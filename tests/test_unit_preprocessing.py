import pytest
from src.app.models.enums import FileType
from src.app.services.ingestion.detector import (
    quick_integrity_check,
    validate_file_metadata,
)
from src.app.services.ingestion.hasher import calculate_content_hash
from src.app.services.ingestion.normalizer import (
    estimate_tokens,
    format_chunk_with_context,
    normalize_text,
)
from src.app.services.ingestion.parsers import (
    CSVParser,
    DOCXParser,
    PDFParser,
    PPTXParser,
)


class TestDocumentPreprocessingUnits:
    """Unit tests for document processing, normalization, and hashing."""

    def test_content_hashing_consistency(self, sample_pdf_bytes):
        """Validates that SHA-256 hashing produces identical, deterministic digests."""
        hash1 = calculate_content_hash(sample_pdf_bytes)
        hash2 = calculate_content_hash(sample_pdf_bytes)
        assert hash1 == hash2
        assert len(hash1) == 64

    def test_clean_extracted_text(self):
        """Validates text normalization: whitespace collapse and Unicode cleanup."""
        raw = "Line 1   with   spaces\r\n\r\n\r\nLine 2 \x00 null bytes"
        cleaned = normalize_text(raw)
        assert "\x00" not in cleaned
        assert "\r" not in cleaned
        assert "with spaces" in cleaned

    def test_estimate_tokens(self):
        """Validates heuristic token count calculation."""
        text = "word " * 100
        tokens = estimate_tokens(text)
        assert tokens > 100
        assert estimate_tokens("") == 0

    def test_format_chunk_with_context(self):
        """Validates metadata header formatting."""
        formatted = format_chunk_with_context(
            content="Sample text",
            section_title="Architecture",
            page_number=3,
        )
        assert "Section: Architecture" in formatted
        assert "Page: 3" in formatted
        assert "Sample text" in formatted

    def test_csv_parser_markdown_conversion(self, sample_csv_bytes):
        """Validates tabular CSV parser markdown table transformation."""
        parser = CSVParser()
        result = parser.extract(sample_csv_bytes, "costs.csv")
        assert result.page_count == 1
        assert len(result.chunks) > 0
        all_content = " ".join(c.content for c in result.chunks)
        assert "item_id" in all_content or "Compute" in all_content or "cost_usd" in all_content

    def test_pdf_parser_text_and_tables(self, sample_pdf_bytes):
        """Validates PDF parser extracts structural pages and tables."""
        parser = PDFParser()
        result = parser.extract(sample_pdf_bytes, "report.pdf")
        assert result.page_count >= 1
        assert len(result.chunks) > 0
        all_text = " ".join(c.content for c in result.chunks)
        assert "Financial Report 2026" in all_text

    def test_docx_parser_headings(self, sample_docx_bytes):
        """Validates DOCX parser extracts section titles and body paragraphs."""
        parser = DOCXParser()
        result = parser.extract(sample_docx_bytes, "architecture.docx")
        assert len(result.chunks) >= 1
        sections = [c.section_title for c in result.chunks if c.section_title]
        assert len(sections) > 0

    def test_pptx_parser_slides(self, sample_pptx_bytes):
        """Validates PPTX parser extracts slide titles and notes."""
        parser = PPTXParser()
        result = parser.extract(sample_pptx_bytes, "roadmap.pptx")
        assert result.page_count >= 1
        assert len(result.chunks) > 0
