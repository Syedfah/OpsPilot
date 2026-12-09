# OpsPilot System Architecture

## Architecture Overview

    React Frontend
          |
    HTTP Gateway
          |
    FastAPI Backend
          |
          +-- PostgreSQL
          |
          +-- Redis Task Queue
          |         |
          |    Background Worker
          |         |
          |    LangGraph Workflow
          |
          +-- ChromaDB
          |
          +-- External LLM API
          |
          +-- MCP Business Tools

This diagram represents logical components and their
relationships rather than every runtime connection.

## Component Responsibilities

### React Frontend

Provides operational screens for vendors, purchase orders,
invoices, documents, policy queries, AI workflows,
human approvals, audit history and system status.

### FastAPI

Handles HTTP requests, schema validation, business services,
reviewer authentication and background task submission.

### PostgreSQL

Stores business records, approval requests, audit events,
background task records and persistent workflow state.

### Redis

Supports background task distribution, caching capabilities
and distributed API rate limiting.

### Background Worker

Processes long-running AI workflows outside the main HTTP
request lifecycle.

### LangGraph

Controls workflow execution, conditional routing,
parallel execution, persistent checkpoints and human
approval interruptions.

### ChromaDB

Stores vector representations of procurement policy
documents for semantic retrieval.

### LLM

Performs structured invoice extraction and generates
policy-grounded responses.

Financial validation and approval eligibility are enforced
through deterministic application logic.

### MCP

Exposes controlled read-only business information through
Model Context Protocol tools.

## Invoice Approval Workflow

1. Process the uploaded invoice document.
2. Extract structured invoice information using an LLM.
3. Execute invoice business validation.
4. Retrieve and analyze procurement policy evidence.
5. Verify approval eligibility.
6. Create an authorized human approval request.
7. Pause and resume after the reviewer decision.
8. Aggregate the final workflow report.

Validation and policy analysis support parallel execution.

## Persistence and Human Approval

Workflow state is persisted using PostgreSQL-backed
LangGraph checkpointing.

The workflow pauses when a human decision is required.
An authorized reviewer records a decision, after which
the saved workflow can resume.

Approval decisions and workflow completion are separate
operations.

## Duplicate Protection

The application uses idempotency keys, PostgreSQL
transaction-level advisory locking and existing task
and approval checks to prevent conflicting submissions
for the same document.

This is application-level protection and is not a
universal guarantee against every duplicate invoice
scenario or direct database modification.

## Reliability Features

- Persistent background task records
- Workflow checkpointing
- Retry and recovery mechanisms
- Task reconciliation
- Duplicate task protection
- Rate limiting
- Structured execution logging
- Approval audit records

## Deployment

The local deployment separates frontend, backend,
background processing, PostgreSQL, Redis and vector
database responsibilities.

The current acceptance scope is a local MVP.
AWS deployment, distributed load testing and complete
production security hardening remain future work.
