"""OCR fallback tests for scanned PDF pages."""

from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.services.pdf import read_pages, read_pages_with_meta


def _image_pdf(lines: list[str]) -> bytes:
    """Make a one-page PDF that only has an image, like a scanned page."""
    image = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.load_default(size=34)
    except TypeError:  # older Pillow fallback
        font = ImageFont.load_default()
    y = 120
    for line in lines:
        draw.text((90, y), line, fill="black", font=font)
        y += 70
    image_buffer = BytesIO()
    image.save(image_buffer, format="PNG")
    image_buffer.seek(0)

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawImage(ImageReader(image_buffer), 0, 0, width=595, height=842)
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _mixed_pdf() -> bytes:
    """First page has text, second page is an image-only scan."""
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 760, "Text page with a normal text layer.")
    pdf.showPage()
    image = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.load_default(size=34)
    except TypeError:
        font = ImageFont.load_default()
    draw.text((90, 120), "Scanned page mentions Inclusion Criteria", fill="black", font=font)
    image_buffer = BytesIO()
    image.save(image_buffer, format="PNG")
    image_buffer.seek(0)
    pdf.drawImage(ImageReader(image_buffer), 0, 0, width=595, height=842)
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def test_ocr_reads_scanned_page():
    data = _image_pdf(["Protocol Section", "Inclusion Criteria", "Age 18 years or older"])
    pages, meta = read_pages_with_meta(data)
    assert len(pages) == 1
    lowered = pages[0].lower()
    assert "inclusion" in lowered
    assert "18" in lowered
    assert meta["ocr_pages"] == [1]
    assert meta["ocr_engine"] == "tesseract"
    assert "Protocol Section" in read_pages(data)[0]


def test_ocr_only_runs_on_pages_without_text():
    data = _mixed_pdf()
    pages, meta = read_pages_with_meta(data)
    assert len(pages) == 2
    assert "normal text layer" in pages[0]
    assert "scanned page" in pages[1].lower()
    assert meta["ocr_pages"] == [2]
