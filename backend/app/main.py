from fastapi import FastAPI

from app.core.config import settings
from app.api.vendors import router as vendor_router
from app.api.purchase_orders import router as purchase_order_router
from app.api.invoices import router as invoice_router
from app.api.validation import router as validation_router
from app.api.documents import router as document_router


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered Enterprise Operations and Workflow Intelligence Platform",
    version=settings.APP_VERSION,
    debug=settings.DEBUG
)


app.include_router(
    vendor_router,
    prefix=settings.API_V1_PREFIX
)

app.include_router(
    purchase_order_router,
    prefix=settings.API_V1_PREFIX
)

app.include_router(
    invoice_router,
    prefix=settings.API_V1_PREFIX
)

app.include_router(
    validation_router,
    prefix=settings.API_V1_PREFIX
)

app.include_router(
    document_router,
    prefix=settings.API_V1_PREFIX
)


@app.get("/")
def home():
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "status": "Application is running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": settings.APP_NAME
    }
# RAG company policy endpoints
from app.api.rag import router as rag_router

app.include_router(
    rag_router,
    prefix=settings.API_V1_PREFIX,
)

from app.api.workflows import router as workflow_router

app.include_router(
    workflow_router,
    prefix=settings.API_V1_PREFIX,
)


# Human approval workflow endpoints
from app.api.approval_workflows import router as approval_workflow_router

app.include_router(
    approval_workflow_router,
    prefix=settings.API_V1_PREFIX,
)


from app.api.background_tasks import router as background_task_router

app.include_router(
    background_task_router,
    prefix=settings.API_V1_PREFIX,
)


# Phase 12 security middleware
from app.security.security_middleware import SecurityMiddleware

app.add_middleware(
    SecurityMiddleware,
    rate_limit=120,
    window_seconds=60,
)
