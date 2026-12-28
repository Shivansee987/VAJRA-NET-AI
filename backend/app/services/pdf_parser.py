import io
import shutil
from dataclasses import dataclass

import pymupdf as fitz


class PDFExtractionError(ValueError):
    pass


@dataclass(frozen=True)
class ExtractedPDF:
    text: str
    page_count: int
    ocr_used: bool
    page_texts: list[str]


def extract_pdf_text(contents: bytes, max_pages: int) -> ExtractedPDF:
    try:
        document = fitz.open(stream=contents, filetype="pdf")
    except (fitz.FileDataError, RuntimeError, ValueError) as error:
        raise PDFExtractionError("The uploaded file is not a readable PDF.") from error

    with document:
        if document.is_encrypted:
            raise PDFExtractionError("Password-protected PDFs cannot be analyzed.")
        if document.page_count == 0:
            raise PDFExtractionError("The PDF contains no pages.")
        if document.page_count > max_pages:
            raise PDFExtractionError(f"The PDF exceeds the {max_pages}-page limit.")
        if any(page.rect.width > 2000 or page.rect.height > 2000 for page in document):
            raise PDFExtractionError("A page exceeds the supported dimensions for safe document processing.")

        page_text = [page.get_text("text") for page in document]
        ocr_used = False
        if sum(len(text.strip()) for text in page_text) < 40:
            if not shutil.which("tesseract"):
                raise PDFExtractionError(
                    "No readable text was found. Scanned PDFs require the Tesseract OCR executable."
                )
            try:
                import pytesseract
                from PIL import Image
            except ImportError as error:
                raise PDFExtractionError(
                    "OCR is unavailable because its Python packages are not installed."
                ) from error

            page_text = []
            for page in document:
                pixmap = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
                image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
                try:
                    page_text.append(pytesseract.image_to_string(image))
                except (pytesseract.TesseractError, RuntimeError) as error:
                    raise PDFExtractionError("OCR could not read this scanned document.") from error
            ocr_used = True

        remaining = 1_500_000
        bounded_page_text = []
        for value in page_text:
            selected = value[:remaining]
            bounded_page_text.append(selected)
            remaining -= len(selected)
            if remaining <= 0:
                break
        text = "\n".join(bounded_page_text).strip()
        if not text:
            raise PDFExtractionError("No readable text could be extracted from this PDF.")
        return ExtractedPDF(
            text=text,
            page_count=document.page_count,
            ocr_used=ocr_used,
            page_texts=bounded_page_text,
        )
