from pathlib import Path
from uuid import uuid4
from app.services.pdf_service import extract_pdf_text


import pymupdf
from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.storage import (
    UPLOAD_DIR,
    DOCUMENT_DIRECTORIES,
    MAX_FILE_SIZE,
    ALLOWED_EXTENSIONS,
    ALLOWED_CONTENT_TYPES
)
from app.models.document import Document


def upload_document(
    db: Session,
    file: UploadFile,
    document_type: str
) -> Document:

    if document_type not in DOCUMENT_DIRECTORIES:
        raise ValueError("Invalid document type.")

    original_filename = Path(file.filename or "").name

    if not original_filename or len(original_filename) > 255:
        raise ValueError("Invalid filename.")

    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Only PDF files are allowed.")

    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise ValueError("Invalid file content type.")

    content = file.file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise ValueError("The uploaded file is empty.")

    if len(content) > MAX_FILE_SIZE:
        raise ValueError("File size exceeds the 10 MB limit.")

    if not content.startswith(b"%PDF-"):
        raise ValueError("The uploaded file is not a valid PDF.")

    try:
        with pymupdf.open(stream=content, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise ValueError(
                    "Password-protected PDFs are not supported."
                )

            if pdf.page_count == 0:
                raise ValueError("The PDF contains no pages.")

    except pymupdf.FileDataError as error:
        raise ValueError("The PDF is damaged or invalid.") from error

    stored_filename = f"{uuid4().hex}.pdf"

    directory = DOCUMENT_DIRECTORIES[document_type]
    directory.mkdir(parents=True, exist_ok=True)

    file_path = directory / stored_filename

    try:
        file_path.write_bytes(content)

        document = Document(
            original_filename=original_filename,
            stored_filename=stored_filename,
            file_path=file_path.relative_to(UPLOAD_DIR).as_posix(),
            document_type=document_type,
            content_type="application/pdf",
            file_size=len(content),
            processing_status="uploaded"
        )

        db.add(document)
        db.flush()
        db.refresh(document)
        db.commit()

    except Exception:
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise

    return document


def get_document(
    db: Session,
    document_id: int
) -> Document | None:
    return db.get(Document, document_id)

def process_document(
    db: Session,
    document_id: int
) -> Document:

    document = get_document(db, document_id)

    if document is None:
        raise ValueError("Document not found.")

    if document.processing_status == "processing":
        raise ValueError("Document is already being processed.")

    document.processing_status = "processing"
    document.error_message = None
    document.extracted_text = None

    db.commit()

    try:
        extracted_text = extract_pdf_text(document.file_path)

    except (ValueError, OSError) as error:
        document.processing_status = "failed"
        document.error_message = str(error)

    except Exception:
        document.processing_status = "failed"
        document.error_message = "Unexpected PDF processing error."

    else:
        document.extracted_text = extracted_text
        document.processing_status = "completed"

    try:
        db.commit()
        db.refresh(document)

    except Exception:
        db.rollback()
        raise

    return document