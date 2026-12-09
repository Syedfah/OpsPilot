
import re

from langchain_core.documents import Document
from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
)

from app.rag.config import (
    CHUNK_SIZE,
    CHUNK_OVERLAP,
)


def create_policy_chunks(
    document_id: int,
    filename: str,
    extracted_text: str,
) -> list[Document]:

    if document_id <= 0:
        raise ValueError("Invalid document ID.")

    if not extracted_text or not extracted_text.strip():
        raise ValueError("Document text cannot be empty.")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    sections = re.split(
        r"(?m)^\[Page\s+(\d+)\]\s*",
        extracted_text.strip()
    )

    if len(sections) < 3 or sections[0].strip():
        raise ValueError(
            "Expected page-numbered PDF text."
        )

    chunks = []

    for index in range(1, len(sections), 2):

        page_number = int(sections[index])
        page_text = sections[index + 1].strip()

        if not page_text:
            continue

        page_chunks = splitter.split_text(page_text)

        for chunk_text in page_chunks:

            chunk_index = len(chunks)

            chunks.append(
                Document(
                    page_content=chunk_text,
                    metadata={
                        "document_id": document_id,
                        "filename": filename,
                        "page_number": page_number,
                        "chunk_index": chunk_index,
                        "document_type": "policy",
                    },
                )
            )

    if not chunks:
        raise ValueError("No readable policy chunks found.")

    return chunks
