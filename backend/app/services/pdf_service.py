from pathlib import Path

import pymupdf

from app.core.storage import UPLOAD_DIR


MAX_PDF_PAGES = 200
MAX_EXTRACTED_CHARACTERS = 500_000


def extract_pdf_text(relative_path: str) -> str:
    upload_root = UPLOAD_DIR.resolve()
    file_path = (upload_root / relative_path).resolve()

    if not file_path.is_relative_to(upload_root):
        raise ValueError("Invalid document path.")

    if not file_path.is_file():
        raise FileNotFoundError("PDF document not found.")

    if file_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF documents are supported.")

    pages = []
    total_characters = 0

    try:
        with pymupdf.open(file_path) as pdf:
            if pdf.needs_pass:
                raise ValueError(
                    "Password-protected PDFs are not supported."
                )

            if pdf.page_count > MAX_PDF_PAGES:
                raise ValueError("PDF exceeds the maximum page limit.")

            for page_number, page in enumerate(pdf, start=1):
                text = page.get_text("text", sort=True).strip()

                if text:
                    page_text = f"[Page {page_number}]\n{text}"
                    total_characters += len(page_text) + 2

                    if total_characters > MAX_EXTRACTED_CHARACTERS:
                        raise ValueError(
                            "Extracted text exceeds the allowed limit."
                        )

                    pages.append(page_text)

    except pymupdf.FileDataError as error:
        raise ValueError("The PDF is damaged or invalid.") from error

    if not pages:
        raise ValueError(
            "No readable text found. OCR may be required."
        )

    return "\n\n".join(pages)