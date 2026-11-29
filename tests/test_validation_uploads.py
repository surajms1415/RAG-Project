import io
import pytest
from fastapi import status

from src.app.core.exceptions import CorruptFileError, FileValidationError
from src.app.models.enums import FileType
from src.app.services.ingestion.detector import (
    quick_integrity_check,
    validate_file_metadata,
)


class TestValidationAndUploadDefenses:
    """Validation tests for document uploads, headers, size caps, and error handling."""

    def test_reject_oversized_file(self):
        """Rejects files that exceed MAX_UPLOAD_SIZE_BYTES."""
        with pytest.raises(FileValidationError) as exc:
            validate_file_metadata("large_archive.pdf", file_size=100 * 1024 * 1024)
        assert "exceeds maximum limit of" in str(exc.value)

    def test_reject_unsupported_file_extension(self):
        """Rejects unapproved file extensions (.exe, .sh, .py)."""
        with pytest.raises(FileValidationError) as exc:
            validate_file_metadata("malicious_script.exe", file_size=500)
        assert "Unsupported file extension" in str(exc.value)

    def test_reject_empty_file(self):
        """Rejects empty 0-byte uploads."""
        with pytest.raises(FileValidationError) as exc:
            validate_file_metadata("empty_doc.pdf", file_size=0)
        assert "Uploaded file is empty" in str(exc.value)

    def test_corrupt_pdf_magic_bytes(self):
        """Detects invalid magic bytes in files disguised as PDF."""
        fake_pdf = b"NOT_A_PDF_HEADER" + b"\x00" * 100
        with pytest.raises(CorruptFileError) as exc:
            quick_integrity_check(fake_pdf, FileType.PDF)
        assert "Invalid PDF header" in str(exc.value)

    def test_corrupt_zip_container_docx(self):
        """Detects non-zip files passed with .docx extension."""
        fake_docx = b"PK\x03\x04corrupted_payload_without_central_directory"
        with pytest.raises(CorruptFileError):
            quick_integrity_check(fake_docx, FileType.DOCX)

    def test_api_upload_unsupported_extension_returns_400(self, client):
        """FastAPI endpoint returns 400 Bad Request for unsupported file upload."""
        res = client.post(
            "/api/v1/documents/upload",
            files={"file": ("unsupported.xyz", b"hello world", "application/octet-stream")},
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_webhook_ingest_missing_payload_returns_422(self, client):
        """Webhook ingest requires either file_base64 or file_url."""
        res = client.post(
            "/api/v1/documents/webhook-ingest",
            json={"filename": "doc.pdf"},
        )
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
