# OpsPilot

## Agentic AI Procurement & Invoice Automation System

OpsPilot is a full-stack AI application that automates
invoice processing, procurement validation, policy analysis
and human approval workflows.

The system combines deterministic business rules with
LLM-powered document extraction, retrieval-augmented
generation and persistent LangGraph orchestration.

## Features

- Vendor and purchase order management
- Invoice management and business validation
- PDF document processing
- Structured AI invoice extraction
- RAG-based procurement policy assistant
- Source citations and policy evidence
- Sequential and parallel workflow execution
- Persistent workflow state
- Role-based human approval
- Background task processing
- Duplicate workflow submission protection
- Approval audit history
- Read-only MCP business tools
- React-based operational dashboard
- Local Docker deployment

## Technology Stack

### Frontend

- React
- JavaScript
- HTML and CSS
- Bootstrap
- Vite
- React Router
- Recharts

### Backend

- Python
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic

### Artificial Intelligence

- LangChain
- LangGraph
- Groq
- Structured LLM outputs
- Sentence Transformers
- ChromaDB
- Retrieval-Augmented Generation
- Model Context Protocol

### Infrastructure

- PostgreSQL
- Redis
- Docker
- Docker Compose
- Background workers

### Testing and Monitoring

- Pytest
- API integration testing
- Workflow execution metrics
- Structured application logging
- LangSmith monitoring integration

## Project Structure

    OpsPilot/
        backend/
        frontend/
        README.md
        ARCHITECTURE.md
        TEST_REPORT.md
        OPSPILOT_PROJECT_STATUS.md

## Installation and Demonstration

See [RUN_APPLICATION.md](RUN_APPLICATION.md) for Docker
image build instructions and database initialization
requirements.

The original local Docker deployment has passed functional
acceptance. Fresh installation from this repository is
pending independent verification.

Once configured:

- Frontend: http://localhost:8080
- Swagger API: http://localhost:8001/docs
- Health endpoint: http://localhost:8001/health

## Project Verification

- 437 passing automated backend tests (recorded result)
- 14 completed local MVP implementation phases
- 20 of 20 business validation checks passed
- 8 completed invoice approval workflow steps
- Six-service local Docker deployment
- API and database-level duplicate submission verification

See [ARCHITECTURE.md](ARCHITECTURE.md) for system design
and [TEST_REPORT.md](TEST_REPORT.md) for testing scope
and known limitations.

All demonstration invoices and procurement policies are
intended as synthetic sample data.


## Security

- Keep environment files and credentials private.
- Never commit API keys or reviewer tokens.
- Approval operations require authorized reviewer credentials.
- Database runtime permissions are restricted.
- Duplicate workflow submissions are checked by the backend.
- Human approval does not authorize or execute payment.

## Project Status

Local MVP implementation and final functional acceptance
scenario completed on 9 December 2026.

Public cloud deployment and additional production hardening
remain future improvements.

## Author

Syed Faheem M
