
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    Query,
    status
)
from app.schemas.invoice_registration import (
    InvoiceRegistrationResponse
)

from app.services.invoice_registration_service import (
    register_invoice_from_extraction,
    InvoiceRegistrationError,
    InvoiceRegistrationNotFoundError
)

from app.schemas.extraction_validation import (
    ExtractionValidationResponse
)

from app.services.extraction_validation_service import (
    validate_invoice_extraction
)


from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.document import (
    DocumentResponse,
    DocumentType,
    DocumentProcessingResponse
)
from app.schemas.invoice_extraction import InvoiceExtractionResponse
from app.services.document_service import (
    upload_document,
    get_document,
    process_document
)
from app.services.invoice_extraction_service import (
    extract_invoice_information,
    InvoiceExtractionError
)
from app.services.invoice_extraction_record_service import (
    save_invoice_extraction,
    get_invoice_extraction,
    get_document_extractions
)


router = APIRouter(
    prefix="/documents",
    tags=["Document Management"]
)


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED
)
def upload_document_endpoint(
    file: UploadFile = File(...),
    document_type: DocumentType = Form(...),
    db: Session = Depends(get_db)
):
    try:
        return upload_document(db, file, document_type)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    finally:
        file.file.close()


@router.get(
    "/{document_id}",
    response_model=DocumentResponse
)
def get_document_endpoint(
    document_id: int,
    db: Session = Depends(get_db)
):
    document = get_document(db, document_id)

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found."
        )

    return document


@router.post(
    "/{document_id}/process",
    response_model=DocumentProcessingResponse
)
def process_document_endpoint(
    document_id: int,
    db: Session = Depends(get_db)
):
    document = get_document(db, document_id)

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found."
        )

    try:
        return process_document(db, document_id)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error)
        )


@router.post(
    "/{document_id}/extract-invoice",
    response_model=InvoiceExtractionResponse,
    status_code=status.HTTP_201_CREATED
)
def extract_invoice_endpoint(
    document_id: int,
    db: Session = Depends(get_db)
):
    document = get_document(db, document_id)

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found."
        )

    if document.document_type != "invoice":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only invoice documents are supported."
        )

    if (
        document.processing_status != "completed"
        or not document.extracted_text
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Process the document before extracting invoice information."
        )

    invoice_text = document.extracted_text

    db.rollback()

    try:
        extracted_data = extract_invoice_information(
            invoice_text
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        ) from None

    except InvoiceExtractionError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error)
        ) from None

    return save_invoice_extraction(
        db=db,
        document_id=document_id,
        extracted_data=extracted_data
    )
@router.get(
    "/{document_id}/extractions",
    response_model=list[InvoiceExtractionResponse]
)
def get_document_extractions_endpoint(
    document_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    document = get_document(db, document_id)

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found."
        )

    return get_document_extractions(
        db=db,
        document_id=document_id,
        skip=skip,
        limit=limit
    )
@router.get(
    "/extractions/{extraction_id}",
    response_model=InvoiceExtractionResponse
)
def get_invoice_extraction_endpoint(
    extraction_id: int,
    db: Session = Depends(get_db)
):
    extraction = get_invoice_extraction(
        db=db,
        extraction_id=extraction_id
    )

    if extraction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice extraction record not found."
        )

    return extraction


@router.post(
    "/extractions/{extraction_id}/validate",
    response_model=ExtractionValidationResponse
)
def validate_invoice_extraction_endpoint(
    extraction_id: int,
    db: Session = Depends(get_db)
):
    record = get_invoice_extraction(db, extraction_id)

    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice extraction record not found."
        )

    return validate_invoice_extraction(
        db=db,
        extraction_id=extraction_id
    )

@router.post(
    "/extractions/{extraction_id}/register",
    response_model=InvoiceRegistrationResponse,
    status_code=status.HTTP_201_CREATED
)
def register_invoice_endpoint(
    extraction_id: int,
    db: Session = Depends(get_db)
):
    try:
        return register_invoice_from_extraction(
            db=db,
            extraction_id=extraction_id
        )

    except InvoiceRegistrationNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error)
        ) from None

    except InvoiceRegistrationError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error)
        ) from None