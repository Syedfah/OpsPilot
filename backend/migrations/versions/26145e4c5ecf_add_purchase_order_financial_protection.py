
"""Add purchase order financial protection.

Revision ID: 26145e4c5ecf
Revises: 38b173131d7d
"""

from typing import Sequence, Union

from alembic import op


revision: str = "26145e4c5ecf"
down_revision: Union[str, Sequence[str], None] = "38b173131d7d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    op.execute("""
        CREATE OR REPLACE FUNCTION enforce_invoice_po_limit()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        DECLARE
            po_record RECORD;
            billed_amount NUMERIC;
        BEGIN
            IF NEW.invoice_amount IS NULL
               OR NEW.invoice_amount <= 0 THEN

                RAISE EXCEPTION 'Invoice amount must be positive.'
                    USING ERRCODE = '23514',
                    CONSTRAINT = 'ck_invoice_positive_amount';
            END IF;

            IF NEW.po_id IS NULL THEN
                RETURN NEW;
            END IF;

            SELECT
                po_id,
                vendor_id,
                total_amount,
                currency,
                status
            INTO po_record
            FROM purchase_orders
            WHERE po_id = NEW.po_id
            FOR UPDATE;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Purchase order not found.'
                    USING ERRCODE = '23503';
            END IF;

            IF LOWER(TRIM(po_record.status)) = 'cancelled' THEN
                RAISE EXCEPTION
                    'Cannot invoice a cancelled purchase order.'
                    USING ERRCODE = '23514',
                    CONSTRAINT = 'ck_invoice_po_status';
            END IF;

            IF NEW.vendor_id <> po_record.vendor_id THEN
                RAISE EXCEPTION
                    'Invoice vendor does not match purchase order.'
                    USING ERRCODE = '23514',
                    CONSTRAINT = 'ck_invoice_po_vendor';
            END IF;

            IF NEW.currency <> po_record.currency THEN
                RAISE EXCEPTION
                    'Invoice currency does not match purchase order.'
                    USING ERRCODE = '23514',
                    CONSTRAINT = 'ck_invoice_po_currency';
            END IF;

            IF TG_OP = 'UPDATE' THEN
                SELECT COALESCE(SUM(invoice_amount), 0)
                INTO billed_amount
                FROM invoices
                WHERE po_id = NEW.po_id
                  AND invoice_id <> OLD.invoice_id;
            ELSE
                SELECT COALESCE(SUM(invoice_amount), 0)
                INTO billed_amount
                FROM invoices
                WHERE po_id = NEW.po_id;
            END IF;

            IF billed_amount + NEW.invoice_amount
               > po_record.total_amount THEN

                RAISE EXCEPTION
                    'Invoice exceeds remaining purchase order balance.'
                    USING ERRCODE = '23514',
                    CONSTRAINT = 'ck_invoice_po_balance';
            END IF;

            RETURN NEW;
        END;
        $$;
    """)

    op.execute("""
        CREATE TRIGGER trg_invoice_po_limit
        BEFORE INSERT OR UPDATE OF
            po_id,
            vendor_id,
            invoice_amount,
            currency
        ON invoices
        FOR EACH ROW
        EXECUTE FUNCTION enforce_invoice_po_limit();
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION enforce_po_update_limit()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        DECLARE
            billed_amount NUMERIC;
        BEGIN
            SELECT COALESCE(SUM(invoice_amount), 0)
            INTO billed_amount
            FROM invoices
            WHERE po_id = OLD.po_id;

            IF NEW.total_amount < billed_amount THEN
                RAISE EXCEPTION
                    'Purchase order amount cannot be below invoiced amount.'
                    USING ERRCODE = '23514',
                    CONSTRAINT = 'ck_po_billed_amount';
            END IF;

            IF EXISTS (
                SELECT 1
                FROM invoices
                WHERE po_id = OLD.po_id
                  AND (
                      vendor_id <> NEW.vendor_id
                      OR currency <> NEW.currency
                  )
            ) THEN
                RAISE EXCEPTION
                    'Purchase order changes conflict with linked invoices.'
                    USING ERRCODE = '23514',
                    CONSTRAINT = 'ck_po_invoice_consistency';
            END IF;

            RETURN NEW;
        END;
        $$;
    """)

    op.execute("""
        CREATE TRIGGER trg_po_update_limit
        BEFORE UPDATE OF
            total_amount,
            vendor_id,
            currency
        ON purchase_orders
        FOR EACH ROW
        EXECUTE FUNCTION enforce_po_update_limit();
    """)


def downgrade() -> None:

    op.execute("""
        DROP TRIGGER IF EXISTS
        trg_po_update_limit ON purchase_orders;
    """)

    op.execute("""
        DROP FUNCTION IF EXISTS enforce_po_update_limit();
    """)

    op.execute("""
        DROP TRIGGER IF EXISTS
        trg_invoice_po_limit ON invoices;
    """)

    op.execute("""
        DROP FUNCTION IF EXISTS enforce_invoice_po_limit();
    """)
