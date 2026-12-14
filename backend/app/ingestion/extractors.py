import io
import re
import unicodedata

import fitz
from docx import Document as DocxDocument


class ExtractionError(ValueError):
    """Raised when a supported document cannot yield readable text."""


def clean_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value)
    value = value.replace("\x00", "")
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def extract_text(content: bytes, extension: str) -> list[tuple[int | None, str]]:
    """Return ordered (page number, text) pairs; page is None when unavailable."""
    try:
        if extension == "pdf":
            with fitz.open(stream=content, filetype="pdf") as pdf:
                pages = [(index + 1, clean_text(page.get_text())) for index, page in enumerate(pdf)]
        elif extension == "docx":
            document = DocxDocument(io.BytesIO(content))
            parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
            for table in document.tables:
                for row in table.rows:
                    parts.append(" | ".join(cell.text.strip() for cell in row.cells))
            pages = [(None, clean_text("\n".join(parts)))]
        elif extension in {"txt", "md"}:
            pages = [(None, clean_text(content.decode("utf-8")))]
        else:
            raise ExtractionError("Unsupported document format")
    except (fitz.FileDataError, fitz.EmptyFileError, UnicodeDecodeError, ValueError) as exc:
        if isinstance(exc, ExtractionError):
            raise
        raise ExtractionError("The document could not be read") from exc
    except Exception as exc:
        raise ExtractionError("The document could not be read") from exc

    pages = [(page, text) for page, text in pages if text]
    if not pages:
        raise ExtractionError("No extractable text was found in this document")
    return pages
