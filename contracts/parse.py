"""Read a contract from .txt or .pdf. Pages without text are scans, and are read with OCR."""
from pathlib import Path

from pypdf import PdfReader

MIN_WORDS_ON_PAGE = 10


def read_contract(path: str | Path) -> str:
    path = Path(path)
    if path.suffix.lower() != ".pdf":
        return path.read_text(encoding="utf-8")
    pages = []
    for number, page in enumerate(PdfReader(path).pages):
        text = page.extract_text() or ""
        if len(text.split()) < MIN_WORDS_ON_PAGE and len(page.images):
            from contracts.ocr import read_page
            text = read_page(path, number)
        pages.append(text)
    text = "\n\n".join(pages)
    if len(text.split()) < 50:
        raise ValueError(f"{path.name} has almost no text.")
    return text
