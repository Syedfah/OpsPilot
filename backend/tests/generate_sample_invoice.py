from pathlib import Path

import pymupdf


output_dir = Path(__file__).resolve().parent / "sample_documents"
output_dir.mkdir(parents=True, exist_ok=True)

output_path = output_dir / "sample_invoice_002.pdf"

invoice_text = """
TAX INVOICE

Vendor: Global Office Supplies
Vendor Tax ID: GSTIN987654

Bill To: OpsPilot Enterprise

Invoice Number: INV-2026-002
Purchase Order Number: PO-2026-001

Invoice Date: 2026-12-01
Due Date: 2026-12-31

Item: Office Equipment
Quantity: 10
Unit Price: INR 10,000.00

Subtotal: INR 100,000.00
Tax Amount: INR 25,000.00

Total Invoice Amount: INR 125,000.00
Currency: INR

Payment Terms: 30 Days

Thank you for your business.
"""

with pymupdf.open() as document:
    page = document.new_page()

    page.insert_text(
        (50, 50),
        invoice_text.strip(),
        fontsize=12
    )

    document.save(output_path)

print("Sample invoice PDF created successfully!")
print("File:", output_path)