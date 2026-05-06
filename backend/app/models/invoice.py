from sqlmodel import SQLModel, Field, Relationship
from typing import Optional, List
from datetime import datetime
from enum import Enum
import json


class InvoiceStatus(str, Enum):
    PENDING = "pending"       # Parsed, awaiting CA review
    REVIEWING = "reviewing"   # CA is reviewing
    APPROVED = "approved"     # CA approved, ready for Tally export
    EXPORTED = "exported"     # Pushed to Tally
    REJECTED = "rejected"     # CA rejected
    FAILED = "failed"         # Parse/match failed


class DocumentType(str, Enum):
    PURCHASE_INVOICE = "purchase_invoice"
    SALES_INVOICE = "sales_invoice"
    DELIVERY_CHALLAN = "delivery_challan"
    CREDIT_NOTE = "credit_note"
    DEBIT_NOTE = "debit_note"
    RECEIPT = "receipt"
    UNKNOWN = "unknown"


class LineItemBase(SQLModel):
    raw_description: str
    matched_item_name: Optional[str] = None
    matched_item_id: Optional[str] = None
    match_confidence: Optional[float] = None
    hsn_code: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    rate: Optional[float] = None
    amount: Optional[float] = None
    cgst_rate: Optional[float] = None
    cgst_amount: Optional[float] = None
    sgst_rate: Optional[float] = None
    sgst_amount: Optional[float] = None
    igst_rate: Optional[float] = None
    igst_amount: Optional[float] = None
    needs_review: bool = False


class LineItem(LineItemBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    invoice_id: Optional[int] = Field(default=None, foreign_key="invoice.id")
    invoice: Optional["Invoice"] = Relationship(back_populates="line_items")


class Invoice(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Source
    whatsapp_message_id: Optional[str] = Field(default=None, index=True)
    whatsapp_from: Optional[str] = None
    media_url: Optional[str] = None
    image_path: Optional[str] = None

    # CA / Client
    ca_id: Optional[str] = Field(default=None, index=True)
    client_gstin: Optional[str] = None

    # Parsed document data
    status: InvoiceStatus = Field(default=InvoiceStatus.PENDING)
    document_type: DocumentType = Field(default=DocumentType.UNKNOWN)
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    party_name: Optional[str] = None
    party_gstin: Optional[str] = None
    party_ledger_name: Optional[str] = None   # Matched Tally ledger
    party_match_confidence: Optional[float] = None

    subtotal: Optional[float] = None
    total_cgst: Optional[float] = None
    total_sgst: Optional[float] = None
    total_igst: Optional[float] = None
    total_amount: Optional[float] = None
    narration: Optional[str] = None

    # Raw LLM output for debugging
    raw_parse_result: Optional[str] = None
    parse_error: Optional[str] = None

    # CA review
    ca_notes: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    exported_at: Optional[datetime] = None
    tally_voucher_id: Optional[str] = None

    line_items: List[LineItem] = Relationship(back_populates="invoice")
