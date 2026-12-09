from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

UPLOAD_DIR = BASE_DIR / "uploads"

DOCUMENT_DIRECTORIES = {
    "invoice": UPLOAD_DIR / "invoices",
    "purchase_order": UPLOAD_DIR / "purchase_orders",
    "policy": UPLOAD_DIR / "policies",
    "vendor_document": UPLOAD_DIR / "vendor_documents"
}

MAX_FILE_SIZE = 10 * 1024 * 1024

ALLOWED_EXTENSIONS = {".pdf"}

ALLOWED_CONTENT_TYPES = {"application/pdf"}


def initialize_storage() -> None:
    for directory in DOCUMENT_DIRECTORIES.values():
        directory.mkdir(parents=True, exist_ok=True)