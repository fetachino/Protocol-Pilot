"""PDF validation and page text reading."""

from __future__ import annotations

from io import BytesIO
from pathlib import PurePath

from pypdf import PdfReader


class PdfError(ValueError):
    """A clear PDF problem with an HTTP status code."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def safe_filename(filename: str) -> str:
    """Keep only the base name of an uploaded file."""
    name = PurePath(filename or "protocol.pdf").name
    return name[:180] or "protocol.pdf"


def validate_pdf(data: bytes, filename: str, max_mb: int) -> None:
    """Check size, extension, and PDF magic bytes before parsing."""
    if not data:
        raise PdfError("The uploaded file is empty.", 400)
    if len(data) > max_mb * 1024 * 1024:
        raise PdfError(f"The PDF is too large. The limit is {max_mb} MB.", 413)
    if not filename.lower().endswith(".pdf"):
        raise PdfError("Only PDF files are accepted.", 400)
    if not data[:5].startswith(b"%PDF-"):
        raise PdfError("This file is not a valid PDF. Upload a file exported as PDF.", 400)


def read_pages(data: bytes) -> list[str]:
    """Read text for each PDF page. Scanned PDFs without text are rejected."""
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:
                raise PdfError("This PDF is password protected. Remove the password and upload it again.", 422) from exc
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
    except PdfError:
        raise
    except Exception as exc:
        raise PdfError("Could not read this PDF. The file may be damaged or password protected.", 422) from exc
    if not pages:
        raise PdfError("This PDF has no pages.", 422)
    if not any(page.strip() for page in pages):
        raise PdfError("This PDF has no readable text layer. Scanned PDFs need OCR and are not supported in version 1.", 422)
    return pages
