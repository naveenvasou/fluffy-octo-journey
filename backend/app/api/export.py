"""
Tally export endpoints: generate XML vouchers and optionally push to Tally.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlmodel import Session, select
from datetime import datetime
from typing import List

from app.core.database import get_session
from app.models.invoice import Invoice, LineItem, InvoiceStatus
from app.services.tally import generate_voucher_xml, push_to_tally

router = APIRouter()


@router.get("/{invoice_id}/xml")
def download_voucher_xml(
    invoice_id: int,
    company_name: str = Query(default=None),
    session: Session = Depends(get_session),
):
    """Download Tally-importable XML for an approved invoice."""
    invoice = session.get(Invoice, invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if invoice.status not in (InvoiceStatus.APPROVED, InvoiceStatus.EXPORTED):
        raise HTTPException(status_code=400, detail="Invoice must be approved before export")

    line_items = session.exec(select(LineItem).where(LineItem.invoice_id == invoice_id)).all()
    xml_content = generate_voucher_xml(invoice, list(line_items), company_name)

    filename = f"voucher_{invoice_id}_{invoice.invoice_date or 'undated'}.xml"
    return Response(
        content=xml_content,
        media_type="application/xml",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.post("/{invoice_id}/push-to-tally")
async def push_invoice_to_tally(
    invoice_id: int,
    company_name: str = Query(default=None),
    session: Session = Depends(get_session),
):
    """Push approved invoice directly to Tally's HTTP server."""
    invoice = session.get(Invoice, invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if invoice.status != InvoiceStatus.APPROVED:
        raise HTTPException(status_code=400, detail="Invoice must be approved before pushing")

    line_items = session.exec(select(LineItem).where(LineItem.invoice_id == invoice_id)).all()
    xml_content = generate_voucher_xml(invoice, list(line_items), company_name)

    result = await push_to_tally(xml_content)
    if result["success"]:
        invoice.status = InvoiceStatus.EXPORTED
        invoice.exported_at = datetime.utcnow()
        invoice.updated_at = datetime.utcnow()
        session.add(invoice)
        session.commit()

    return result


@router.post("/batch-export")
async def batch_export(
    invoice_ids: List[int],
    company_name: str = Query(default=None),
    session: Session = Depends(get_session),
):
    """Generate a single combined XML file for multiple approved invoices."""
    results = []
    xml_parts = []

    for invoice_id in invoice_ids:
        invoice = session.get(Invoice, invoice_id)
        if not invoice or invoice.status != InvoiceStatus.APPROVED:
            results.append({"invoice_id": invoice_id, "skipped": True, "reason": "not approved"})
            continue

        line_items = session.exec(select(LineItem).where(LineItem.invoice_id == invoice_id)).all()
        xml_content = generate_voucher_xml(invoice, list(line_items), company_name)
        xml_parts.append(xml_content)
        results.append({"invoice_id": invoice_id, "exported": True})

    # Combine into a single importable file
    combined = "\n".join(xml_parts)
    return Response(
        content=combined,
        media_type="application/xml",
        headers={"Content-Disposition": "attachment; filename=batch_export.xml"},
    )
