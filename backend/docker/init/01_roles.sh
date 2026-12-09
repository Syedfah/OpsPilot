#!/bin/sh
set -eu

psql -v ON_ERROR_STOP=1 \
    --username "$POSTGRES_USER" \
    --dbname "$POSTGRES_DB" \
    --set=runtime_password="$OPSPILOT_RUNTIME_PASSWORD" <<'SQL'

CREATE ROLE opspilot_app NOLOGIN;

CREATE ROLE opspilot_audit_writer NOLOGIN;

CREATE ROLE opspilot_runtime
    LOGIN
    INHERIT
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS
    PASSWORD :'runtime_password';

GRANT opspilot_app TO opspilot_runtime;
GRANT opspilot_audit_writer TO opspilot_runtime;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;

GRANT CONNECT ON DATABASE opspilot_db
TO opspilot_app;

GRANT USAGE ON SCHEMA public
TO opspilot_app, opspilot_audit_writer;

SQL

echo "OpsPilot database roles initialized."
