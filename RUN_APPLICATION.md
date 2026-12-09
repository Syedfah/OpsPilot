# Running OpsPilot

OpsPilot is a full-stack agentic AI procurement and invoice
automation application.

The original six-service local Docker deployment was
functionally verified on 9 December 2026.

A fresh installation from this repository has not yet
completed independent end-to-end verification.

## Prerequisites

- Docker Engine and Docker Compose v2
- Node.js and npm compatible with the frontend package
- Internet access for dependency and model downloads
- A valid Groq API key
- Sufficient RAM and disk space

## 1. Environment configuration

From the repository root, using a Linux or WSL terminal:

```bash
cd backend
cp .env.docker.example .env.docker
cp .env.container.example .env.container
```

Generate unique passwords locally.

Configure the PostgreSQL administrator password,
runtime database password and Redis password in .env.docker.

Configure DB_PASSWORD in .env.container using the same
runtime password.

Set GROQ_API_KEY to your own API key.

Configure OPSPILOT_REDIS_URL using this format:

    redis://:YOUR_REDIS_PASSWORD@redis:6379/0

Use URL-safe generated passwords or correctly URL-encode
passwords when constructing connection URLs.

Never commit populated environment files.

## 2. Build backend images

From the backend directory:

```bash
docker build -t opspilot-backend:1.0.5 .
docker tag opspilot-backend:1.0.5 opspilot-backend:1.0.2
```

The second tag allows the existing Compose configuration
to use the same backend image for ChromaDB.

This image compatibility must be verified during a fresh
deployment.

## 3. Build frontend image

From the repository root:

```bash
cd frontend
npm ci
npm run build
```

Create a temporary Docker build context:

```bash
build_dir=$(mktemp -d)
cp docker/offline/Dockerfile "$build_dir/"
cp docker/offline/server.py "$build_dir/"
cp -r dist "$build_dir/"
docker build -t opspilot-frontend:1.0.0-offline "$build_dir"
```

## 4. Initialize infrastructure

From the backend directory:

```bash
docker compose --env-file .env.docker up -d postgres redis chroma
docker compose --env-file .env.docker ps
```

PostgreSQL initialization scripts create restricted
application roles on a new database volume.

Do not delete an existing database volume to repeat
initialization.

## 5. Database bootstrap requirements

Before starting the complete application, an administrator
must complete the following:

- Apply all Alembic migrations.
- Initialize LangGraph checkpoint and store tables.
- Grant the runtime role required table and sequence access.
- Preserve restricted permissions for approval audit records.
- Verify database connections using the runtime role.

The persistence setup implementation is located at:

    backend/app/persistence/setup.py

A fully verified automated bootstrap procedure is pending.

Do not run migrations or administrative setup against
an existing production database without a backup.

## 6. Application bootstrap requirements

Configure reviewer identities and SHA256 token hashes.

Upload and index the trusted sample procurement policy.

Set the approved policy document ID to the actual indexed
document ID and verify its extracted-content hash.

Restart the application after changing environment settings.

## 7. Start the configured application

After completing database and application initialization:

```bash
docker compose --env-file .env.docker up -d
docker compose --env-file .env.docker ps
```

## Application endpoints

- Frontend: http://localhost:8080
- Swagger: http://localhost:8001/docs
- Backend health: http://localhost:8001/health

## Stop the application

```bash
docker compose --env-file .env.docker stop
```

This preserves the database volumes.

## Installation status

These instructions document the build process and required
initialization stages. They are not yet a verified one-command
fresh installation.

The existing local MVP has passed functional acceptance.
Public cloud deployment and further production hardening
remain future work.
