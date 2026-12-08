"""Safe text extraction from uploaded resumes (PDF, DOCX, TXT).

Files are processed in memory and never stored. Limits guard against
oversized, malformed and decompression-bomb documents.
"""

import io
import re
import zipfile
from dataclasses import dataclass

from defusedxml import ElementTree as SafeET
from pypdf import PdfReader

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 15
MAX_DOCX_XML_BYTES = 10 * 1024 * 1024
MAX_ZIP_ENTRIES = 1000
MAX_TEXT_CHARS = 60_000
MIN_TEXT_CHARS = 50

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SPACES = re.compile(r"[ \t\u00a0]+")
_BLANK_LINES = re.compile(r"\n{3,}")


class ResumeFileError(ValueError):
    """The file can't be used. The message is safe to show the user."""


@dataclass
class ExtractedResume:
    file_type: str
    text: str
    truncated: bool


def extract_resume_text(filename: str, data: bytes) -> ExtractedResume:
    """Extract clean text from an uploaded resume, or raise ResumeFileError."""
    if not data:
        raise ResumeFileError("The file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ResumeFileError("The file is larger than 5 MB.")

    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension == "pdf":
        if not data.startswith(b"%PDF-"):
            raise ResumeFileError("This file is not a valid PDF.")
        raw = _pdf_text(data)
    elif extension == "docx":
        if not data.startswith(b"PK\x03\x04"):
            raise ResumeFileError("This file is not a valid Word (.docx) document.")
        raw = _docx_text(data)
    elif extension == "txt":
        raw = _txt_text(data)
    elif extension == "doc":
        raise ResumeFileError(
            "Old Word (.doc) files aren't supported. Save it as .docx or PDF and try again."
        )
    else:
        raise ResumeFileError("Upload a PDF, Word (.docx) or text (.txt) file.")

    text = _clean(raw)
    if len(text) < MIN_TEXT_CHARS:
        if extension == "pdf":
            raise ResumeFileError(
                "No readable text was found. If this is a scanned PDF, "
                "upload a Word or text version instead."
            )
        raise ResumeFileError("The file has too little text to be a resume.")

    return ExtractedResume(
        file_type=extension,
        text=text[:MAX_TEXT_CHARS],
        truncated=len(text) > MAX_TEXT_CHARS,
    )


def _pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ResumeFileError(
                "Password-protected PDFs aren't supported. Remove the password and try again."
            )
        if len(reader.pages) > MAX_PDF_PAGES:
            raise ResumeFileError(f"The PDF has more than {MAX_PDF_PAGES} pages.")
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except ResumeFileError:
        raise
    except Exception as exc:  # malformed PDFs raise many different exception types
        raise ResumeFileError(
            "This PDF couldn't be read. Try saving it again, or upload a Word version."
        ) from exc


def _docx_text(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if len(archive.infolist()) > MAX_ZIP_ENTRIES:
                raise ResumeFileError("This Word document has an unusual structure and can't be read.")
            try:
                info = archive.getinfo("word/document.xml")
            except KeyError:
                raise ResumeFileError("This file is not a valid Word (.docx) document.") from None
            if info.file_size > MAX_DOCX_XML_BYTES:
                raise ResumeFileError("This Word document is too large to process.")
            xml = archive.read(info)
        root = SafeET.fromstring(xml)
    except ResumeFileError:
        raise
    except Exception as exc:
        raise ResumeFileError(
            "This Word document couldn't be read. Try saving it again, or upload a PDF."
        ) from exc

    lines = []
    for paragraph in root.iter(f"{_W}p"):
        parts = []
        for node in paragraph.iter():
            if node.tag == f"{_W}t" and node.text:
                parts.append(node.text)
            elif node.tag == f"{_W}tab":
                parts.append("\t")
            elif node.tag in (f"{_W}br", f"{_W}cr"):
                parts.append("\n")
        lines.append("".join(parts))
    return "\n".join(lines)


def _txt_text(data: bytes) -> str:
    if b"\x00" in data:
        raise ResumeFileError("This doesn't look like a text file.")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            return data.decode("cp1252")
        except UnicodeDecodeError:
            raise ResumeFileError(
                "This text file's encoding isn't supported. Save it as UTF-8 and try again."
            ) from None


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_CHARS.sub("", text)
    lines = [_SPACES.sub(" ", line).strip() for line in text.split("\n")]
    return _BLANK_LINES.sub("\n\n", "\n".join(lines)).strip()