"""Document text extraction (PDF, DOCX, TXT). Scanned PDFs with no text layer are reported, not guessed."""
import io

ALLOWED = {"pdf", "docx", "txt"}


class ExtractError(Exception):
    pass


def extract_pages(filename: str, data: bytes) -> list:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED:
        raise ExtractError(f"Unsupported file type '.{ext}'. Allowed: PDF, DOCX, TXT.")
    try:
        if ext == "txt":
            return [(1, data.decode("utf-8", errors="replace"))]
        if ext == "docx":
            from docx import Document
            doc = Document(io.BytesIO(data))
            return [(1, "\n".join(p.text for p in doc.paragraphs))]
        from pypdf import PdfReader
        pages = [(i + 1, p.extract_text() or "") for i, p in enumerate(PdfReader(io.BytesIO(data)).pages)]
    except ExtractError:
        raise
    except Exception as e:
        raise ExtractError(f"Could not read the document (corrupted or protected): {type(e).__name__}")
    if not any(t.strip() for _, t in pages):
        pages = _ocr_pdf(data)      # raises ExtractError with instructions if OCR is not available
    return pages


def ocr_available() -> bool:
    try:
        import pytesseract, pypdfium2  # noqa: F401
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def _ocr_pdf(data: bytes) -> list:
    from ..core.config import get_settings
    if not get_settings().ocr_enabled or not ocr_available():
        raise ExtractError("No text found. This looks like a scanned PDF. Enable OCR (OCR_ENABLED=true, install pytesseract, "
                           "pypdfium2 and the tesseract program; see docs/RAG.md) or run `ocrmypdf` first and re-upload.")
    import pytesseract, pypdfium2
    pdf = pypdfium2.PdfDocument(data)
    out = [(i + 1, pytesseract.image_to_string(pdf[i].render(scale=2).to_pil(), lang="eng+hin+kan")) for i in range(len(pdf))]
    if not any(t.strip() for _, t in out):
        raise ExtractError("OCR ran but found no readable text.")
    return out
