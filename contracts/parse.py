"""Read a contract from .txt or a text PDF. Scans need OCR, which comes later with Docling."""
from pathlib import Path

from pypdf import PdfReader


def read_contract(path: str | Path) -> str:
    path = Path(path)
    if path.suffix.lower() != ".pdf":
        return path.read_text(encoding="utf-8")
    text = "\n\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    if len(text.split()) < 50:
        raise ValueError(f"{path.name} has almost no text. It is probably a scan and needs OCR.")
    return text
