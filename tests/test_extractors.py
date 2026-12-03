from io import BytesIO

from docx import Document as DocxDocument
from pypdf import PdfWriter

from docflow_agent.infrastructure.parsing.docx import extract_docx_text
from docflow_agent.infrastructure.parsing.pdf import (
    extract_pdf_pages,
    extract_pdf_text,
)


def test_extract_docx_text() -> None:
    document = DocxDocument()
    document.add_paragraph("Привет, Калининград!")
    buffer = BytesIO()
    document.save(buffer)

    assert extract_docx_text(buffer.getvalue()) == "Привет, Калининград!"


def test_extract_pdf_blank_page() -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = BytesIO()
    writer.write(buffer)

    text, pages = extract_pdf_text(buffer.getvalue())

    assert pages == 1
    assert text == ""


def test_extract_pdf_pages_blank_page() -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = BytesIO()
    writer.write(buffer)

    pages = extract_pdf_pages(buffer.getvalue())

    assert pages == [""]
