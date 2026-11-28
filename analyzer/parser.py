"""Extract plain text from uploaded resume files (PDF, DOCX, TXT)."""
import io
import re

ALLOWED = {".pdf", ".docx", ".txt", ".md"}


class ParseError(Exception):
    pass


def _clean(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _pdf(data):
    from pypdf import PdfReader
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ParseError("This PDF is password protected.")
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    except ParseError:
        raise
    except Exception as exc:  # corrupt file etc.
        raise ParseError("Could not read this PDF file.") from exc


def _docx(data):
    import docx
    try:
        d = docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise ParseError("Could not read this DOCX file.") from exc
    lines = [p.text for p in d.paragraphs]
    for table in d.tables:  # many templates keep content inside tables
        for row in table.rows:
            for cell in row.cells:
                lines.extend(p.text for p in cell.paragraphs)
    return "\n".join(lines)


def extract_text(filename, data):
    name = (filename or "").lower()
    ext = "." + name.rsplit(".", 1)[-1] if "." in name else ""
    if ext not in ALLOWED:
        raise ParseError("Unsupported file type. Upload a PDF, DOCX or TXT file.")
    if ext == ".pdf":
        text = _pdf(data)
    elif ext == ".docx":
        text = _docx(data)
    else:
        text = data.decode("utf-8", errors="ignore")
    text = _clean(text)
    if len(text) < 80:
        raise ParseError("Very little text was found. If this is a scanned PDF/image, paste the text instead.")
    return text
