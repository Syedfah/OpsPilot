
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

from sqlalchemy import select, delete, func, text
from sqlalchemy.exc import IntegrityError

from app.database.connection import SessionLocal
from app.models.vendor import Vendor
from app.models.purchase_order import PurchaseOrder
from app.models.invoice import Invoice


def test_concurrent_invoice_overbilling():
    suffix = uuid4().hex[:12]
    vendor_id = None
    po_id = None

    try:
        with SessionLocal() as db:
            vendor = Vendor(
                vendor_name=f"Concurrency Test {suffix}",
                is_active=True,
            )

            db.add(vendor)
            db.flush()

            po = PurchaseOrder(
                po_number=f"CONCURRENT-PO-{suffix}",
                vendor_id=vendor.vendor_id,
                order_date=date.today(),
                total_amount=Decimal("100000.00"),
                currency="INR",
                status="approved",
            )

            db.add(po)
            db.flush()

            vendor_id = vendor.vendor_id
            po_id = po.po_id

            db.commit()

        barrier = Barrier(2)

        def submit_invoice(worker_id):
            with SessionLocal() as db:
                try:
                    db.execute(text(
                        "SET TRANSACTION ISOLATION LEVEL READ COMMITTED"
                    ))

                    db.execute(text(
                        "SET LOCAL lock_timeout = '10s'"
                    ))

                    db.execute(text(
                        "SET LOCAL statement_timeout = '15s'"
                    ))

                    invoice = Invoice(
                        invoice_number=(
                            f"CONCURRENT-{suffix}-{worker_id}"
                        ),
                        vendor_id=vendor_id,
                        po_id=po_id,
                        invoice_date=date.today(),
                        invoice_amount=Decimal("60000.00"),
                        currency="INR",
                        verification_status="pending",
                    )

                    db.add(invoice)

                    barrier.wait(timeout=10)

                    db.commit()

                    return "accepted"

                except IntegrityError as error:
                    db.rollback()

                    constraint = getattr(
                        getattr(error.orig, "diag", None),
                        "constraint_name",
                        None,
                    )

                    if constraint == "ck_invoice_po_balance":
                        return "rejected_overbilling"

                    raise

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(submit_invoice, 1)
            second = executor.submit(submit_invoice, 2)

            results = [
                first.result(timeout=30),
                second.result(timeout=30),
            ]

        print("\nConcurrent transaction results:", results)

        assert results.count("accepted") == 1
        assert results.count("rejected_overbilling") == 1

        with SessionLocal() as db:
            invoice_count = db.scalar(
                select(func.count(Invoice.invoice_id))
                .where(Invoice.po_id == po_id)
            )

            total = db.scalar(
                select(
                    func.coalesce(
                        func.sum(Invoice.invoice_amount), 0
                    )
                ).where(Invoice.po_id == po_id)
            )

            print("Registered invoices:", invoice_count)
            print("Total invoiced amount:", total)

            assert invoice_count == 1
            assert total == Decimal("60000.00")

        print("CONCURRENCY PROTECTION PASSED")

    finally:
        with SessionLocal() as db:
            if po_id is not None:
                db.execute(
                    delete(Invoice)
                    .where(Invoice.po_id == po_id)
                )

                db.execute(
                    delete(PurchaseOrder)
                    .where(PurchaseOrder.po_id == po_id)
                )

            if vendor_id is not None:
                db.execute(
                    delete(Vendor)
                    .where(Vendor.vendor_id == vendor_id)
                )

            db.commit()

        print("Temporary concurrency test data cleaned up.")
