"""Resume text extraction and redaction (no database or network needed)."""

import io
import zipfile

import pytest

from app.modules.redaction import redact
from app.modules.resume_text import MAX_TEXT_CHARS, ResumeFileError, extract_resume_text

RESUME_LINES = [
    "Priya Sharma",
    "Data Analyst with 3 years of experience in SQL and Power BI",
    "Acme Analytics, Bengaluru, 2021 - 2024",
    "Built weekly sales dashboards used by 40 managers",
]


def make_pdf(lines: list[str]) -> bytes:
    """Build a minimal one-page PDF containing the given lines of text."""
    shown = " ".join(f"({line}) Tj T*" for line in lines)
    content = f"BT /F1 12 Tf 72 720 Td 14 TL {shown} ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        "/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
    ]
    out = "%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out.encode("latin-1")))
        out += f"{number} 0 obj\n{body}\nendobj\n"
    xref_at = len(out.encode("latin-1"))
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    out += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n"
    return out.encode("latin-1")


def make_docx(paragraphs: list[str], padding: int = 0, include_document: bool = True) -> bytes:
    """Build a minimal .docx; `padding` adds highly compressible bytes."""
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    ) + " " * padding
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        if include_document:
            archive.writestr("word/document.xml", xml)
    return buffer.getvalue()


def test_pdf_text_is_extracted():
    result = extract_resume_text("resume.pdf", make_pdf(RESUME_LINES))
    assert result.file_type == "pdf"
    assert "Power BI" in result.text
    assert "Acme Analytics" in result.text


def test_docx_text_is_extracted():
    result = extract_resume_text("Resume.DOCX", make_docx(RESUME_LINES))
    assert result.file_type == "docx"
    assert result.text.splitlines()[1].startswith("Data Analyst")


def test_txt_with_byte_order_mark_is_extracted():
    data = "\ufeff" + "\n".join(RESUME_LINES)
    result = extract_resume_text("resume.txt", data.encode("utf-8"))
    assert result.text.startswith("Priya Sharma")


@pytest.mark.parametrize("filename, data", [
    ("resume.pdf", b"this is plain text pretending to be a pdf"),
    ("resume.docx", b"%PDF-1.4 a pdf pretending to be word"),
    ("resume.doc", b"old word file"),
    ("resume.exe", b"MZ executable"),
    ("resume.txt", b"binary\x00content"),
    ("resume.txt", b""),
    ("resume.pdf", b"%PDF-" + b"0" * (6 * 1024 * 1024)),
], ids=["fake-pdf", "pdf-named-docx", "old-doc", "exe", "binary-txt", "empty", "over-5mb"])
def test_unusable_files_are_rejected(filename, data):
    with pytest.raises(ResumeFileError):
        extract_resume_text(filename, data)


def test_pdf_without_text_suggests_another_format():
    with pytest.raises(ResumeFileError, match="scanned"):
        extract_resume_text("scan.pdf", make_pdf([]))


def test_docx_decompression_bomb_is_rejected():
    bomb = make_docx(RESUME_LINES, padding=11 * 1024 * 1024)
    assert len(bomb) < 1024 * 1024  # tiny on disk, huge when expanded
    with pytest.raises(ResumeFileError, match="too large"):
        extract_resume_text("bomb.docx", bomb)


def test_docx_without_document_is_rejected():
    with pytest.raises(ResumeFileError):
        extract_resume_text("empty.docx", make_docx([], include_document=False))


def test_very_long_text_is_truncated():
    result = extract_resume_text("long.txt", ("word " * 20_000).encode())
    assert result.truncated
    assert len(result.text) == MAX_TEXT_CHARS


def test_contact_details_are_removed():
    text = (
        "Priya Sharma\n"
        "priya.sharma+jobs@gmail.com | +91 98765 43210 | linkedin.com/in/priya-s\n"
        "Portfolio: https://priya.dev/work"
    )
    redacted = redact(text)
    for secret in ["Priya Sharma", "gmail.com", "98765", "linkedin.com/in", "priya.dev"]:
        assert secret not in redacted
    assert redacted.startswith("[NAME]")
    assert "[EMAIL]" in redacted and "[PHONE]" in redacted and "[LINK]" in redacted


def test_dates_and_ordinary_numbers_are_kept():
    text = "Summary\nAcme Analytics 2019 - 2021\nPin 560001\nManaged 40 dashboards"
    assert redact(text) == text


def test_known_name_is_removed_anywhere():
    redacted = redact("Profile\nI am Priya Sharma, a data analyst.", known_names=["Priya Sharma"])
    assert "Priya" not in redacted
    assert "[NAME]" in redacted