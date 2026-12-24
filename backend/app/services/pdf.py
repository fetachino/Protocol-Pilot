"""PDF validation and page text reading with an OCR fallback."""

from __future__ import annotations

import os
import shutil
from io import BytesIO
from pathlib import Path, PurePath

from pypdf import PdfReader

from ..config import get_settings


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


def find_tesseract() -> str | None:
    """Find the Tesseract OCR program from env vars, PATH, or a common install."""
    settings = get_settings()
    candidates = [settings.tesseract_cmd, os.getenv("TESSERACT_CMD"), shutil.which("tesseract")]
    if os.name == "nt":
        candidates.append(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    return None


def _ocr_pages(data: bytes, indexes: list[int]) -> list[str]:
    """Render selected PDF pages to images and read them with Tesseract."""
    tesseract = find_tesseract()
    if tesseract is None:
        raise PdfError(
            "This PDF has no readable text layer and OCR is needed, but Tesseract is not installed. "
            "Install Tesseract OCR or upload a text PDF.",
            422,
        )
    import pypdfium2 as pdfium
    import pytesseract

    pytesseract.pytesseract.tesseract_cmd = tesseract
    try:
        document = pdfium.PdfDocument(data)
    except Exception as exc:
        raise PdfError("Could not read this PDF for OCR. The file may be damaged.", 422) from exc

    results: list[str] = []
    try:
        for index in indexes:
            page = document[index]
            try:
                bitmap = page.render(scale=2.0)
                image = bitmap.to_pil()
                text = pytesseract.image_to_string(image)
                results.append(text.replace("\x0c", "").strip())
                bitmap.close()
            finally:
                page.close()
    except PdfError:
        raise
    except Exception as exc:
        raise PdfError(f"OCR could not read this PDF: {exc}", 422) from exc
    finally:
        document.close()
    return results


def read_pages_with_meta(data: bytes) -> tuple[list[str], dict]:
    """Read page text. Pages without text are read with OCR."""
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

    missing = [index for index, text in enumerate(pages) if not text.strip()]
    meta: dict = {"ocr_pages": [], "ocr_engine": None}
    if missing:
        ocr_texts = _ocr_pages(data, missing)
        for index, text in zip(missing, ocr_texts):
            pages[index] = text
        meta["ocr_pages"] = [index + 1 for index, text in zip(missing, ocr_texts) if text.strip()]
        meta["ocr_engine"] = "tesseract"

    if not any(page.strip() for page in pages):
        raise PdfError("This PDF has no readable text layer, even after OCR. Upload a clearer scan or a text PDF.", 422)
    return pages, meta


def read_pages(data: bytes) -> list[str]:
    """Read text for each PDF page, using OCR for pages without text."""
    pages, _meta = read_pages_with_meta(data)
    return pages
