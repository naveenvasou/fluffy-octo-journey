"""
Invoice management endpoints for the CA dashboard.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel

from app.core.database import get_session
from app.models.invoice import Invoice, LineItem, InvoiceStatus
from app.services import matcher

router = APIRouter()


class LineItemUpdate(BaseModel):
    matched_item_name: Optional[str] = None
    matched_item_id: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    rate: Optional[float] = None
    amount: Optional[float] = None
    hsn_code: Optional[str] = None


class InvoiceReview(BaseModel):
    status: InvoiceStatus
    ca_notes: Optional[str] = None
    party_ledger_name: Optional[str] = None
    line_items: Optional[List[dict]] = None  # Updated line items from CA


@router.get("/", response_model=List[dict])
def list_invoices(
    ca_id: str = Query(default="default_ca"),
    status: Optional[InvoiceStatus] = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
    session: Session = Depends(get_session),
):
    query = select(Invoice).where(Invoice.ca_id == ca_id)
    if status:
        query = query.where(Invoice.status == status)
    query = query.order_by(Invoice.created_at.desc()).offset(offset).limit(limit)
    invoices = session.exec(query).all()

    result = []
    for inv in invoices:
        items = session.exec(select(LineItem).where(LineItem.invoice_id == inv.id)).all()
        needs_attention = any(li.needs_review for li in items) or inv.party_match_confidence is None
        result.append({
            **inv.dict(),
            "line_item_count": len(items),
            "unmatched_items": sum(1 for li in items if li.needs_review),
            "needs_attention": needs_attention,
        })
    return result


@router.get("/{invoice_id}", response_model=dict)
def get_invoice(invoice_id: int, session: Session = Depends(get_session)):
    invoice = session.get(Invoice, invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")

    line_items = session.exec(select(LineItem).where(LineItem.invoice_id == invoice_id)).all()
    return {
        **invoice.dict(),
        "line_items": [li.dict() for li in line_items],
    }


@router.patch("/{invoice_id}/review")
def review_invoice(
    invoice_id: int,
    review: InvoiceReview,
    session: Session = Depends(get_session),
):
    """CA submits their review: approve, reject, or update matched items."""
    invoice = session.get(Invoice, invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")

    if review.party_ledger_name:
        invoice.party_ledger_name = review.party_ledger_name

    if review.line_items:
        existing_items = session.exec(
            select(LineItem).where(LineItem.invoice_id == invoice_id)
        ).all()
        item_map = {li.id: li for li in existing_items}

        for item_update in review.line_items:
            li_id = item_update.get("id")
            li = item_map.get(li_id)
            if not li:
                continue

            # If CA corrected the match, learn from it
            if item_update.get("matched_item_name") and item_update["matched_item_name"] != li.matched_item_name:
                matcher.learn_from_correction(
                    invoice.ca_id,
                    li.raw_description,
                    item_update.get("matched_item_id", ""),
                    item_update["matched_item_name"],
                )

            for field in ("matched_item_name", "matched_item_id", "quantity", "unit", "rate", "amount", "hsn_code"):
                if item_update.get(field) is not None:
                    setattr(li, field, item_update[field])
            li.needs_review = False
            session.add(li)

    invoice.status = review.status
    invoice.ca_notes = review.ca_notes
    invoice.reviewed_at = datetime.utcnow()
    invoice.updated_at = datetime.utcnow()
    session.add(invoice)
    session.commit()
    session.refresh(invoice)
    return {"success": True, "invoice_id": invoice_id, "status": invoice.status}


@router.get("/stats/summary")
def get_stats(ca_id: str = Query(default="default_ca"), session: Session = Depends(get_session)):
    """Dashboard stats for the CA."""
    all_invoices = session.exec(select(Invoice).where(Invoice.ca_id == ca_id)).all()
    counts = {s.value: 0 for s in InvoiceStatus}
    total_value = 0.0

    for inv in all_invoices:
        counts[inv.status] += 1
        if inv.status == InvoiceStatus.APPROVED and inv.total_amount:
            total_value += inv.total_amount

    return {
        "total": len(all_invoices),
        "by_status": counts,
        "approved_value": round(total_value, 2),
        "pending_review": counts[InvoiceStatus.PENDING] + counts[InvoiceStatus.REVIEWING],
    }
