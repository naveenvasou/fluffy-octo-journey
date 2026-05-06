"""
WhatsApp webhook endpoint.
GET  /webhook  → Meta's verification challenge
POST /webhook  → Incoming messages (images, documents)

On receiving an image:
  1. Download media
  2. Parse with LLM
  3. Match line items to Tally masters
  4. Save invoice to DB
  5. Send acknowledgement to sender
"""
import asyncio
from fastapi import APIRouter, Request, Response, BackgroundTasks, Depends, HTTPException, Query
from sqlmodel import Session
from datetime import datetime
import structlog

from app.core.config import settings
from app.core.database import get_session
from app.models.invoice import Invoice, LineItem, InvoiceStatus, DocumentType
from app.services import whatsapp, parser, matcher

log = structlog.get_logger()
router = APIRouter()

# Maps WhatsApp sender number → CA ID (in production, this comes from a DB lookup)
# For MVP, the CA configures which numbers belong to their clients
def _resolve_ca_id(from_number: str, session: Session) -> str:
    # TODO: look up in a ClientPhoneMapping table
    # For now, return a default CA ID
    return "default_ca"


@router.get("/webhook")
async def verify_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    """Meta's webhook verification handshake."""
    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN:
        log.info("webhook_verified")
        return Response(content=hub_challenge, media_type="text/plain")
    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("/webhook")
async def receive_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
):
    """Receive and enqueue incoming WhatsApp messages."""
    payload = await request.json()
    raw_body = await request.body()

    # Signature verification (skip in debug mode)
    if not settings.DEBUG:
        sig = request.headers.get("X-Hub-Signature-256", "")
        if not whatsapp.verify_webhook_signature(raw_body, sig):
            raise HTTPException(status_code=401, detail="Invalid signature")

    message = whatsapp.parse_incoming_message(payload)
    if not message:
        return {"status": "ignored"}

    if message["type"] in ("image", "document"):
        ca_id = _resolve_ca_id(message["from"], session)
        background_tasks.add_task(
            _process_invoice_message,
            message=message,
            ca_id=ca_id,
        )
        log.info("invoice_message_queued", from_number=message["from"], ca_id=ca_id)

    return {"status": "ok"}


async def _process_invoice_message(message: dict, ca_id: str):
    """Background task: full pipeline from image to saved invoice."""
    from app.core.database import get_session as _get_session
    from sqlmodel import Session as _Session

    with _Session(get_session.__wrapped__() if hasattr(get_session, '__wrapped__') else __import__('app.core.database', fromlist=['engine']).engine) as session:
        await _run_pipeline(message, ca_id, session)


async def _run_pipeline(message: dict, ca_id: str, session: Session):
    from app.core.database import engine
    from sqlmodel import Session

    with Session(engine) as session:
        # 1. Download media
        image_path = await whatsapp.download_media(
            message["media_id"],
            message.get("mime_type", "image/jpeg"),
        )
        if not image_path:
            await whatsapp.send_failure_notice(message["from"], message.get("phone_number_id"))
            return

        # 2. Create placeholder invoice
        invoice = Invoice(
            whatsapp_message_id=message["message_id"],
            whatsapp_from=message["from"],
            image_path=image_path,
            ca_id=ca_id,
            status=InvoiceStatus.PENDING,
        )
        session.add(invoice)
        session.commit()
        session.refresh(invoice)

        try:
            # 3. Parse with LLM
            parse_result = await parser.parse_invoice_image(image_path, ca_id)
            invoice.raw_parse_result = str(parse_result)

            if parse_result.get("error") or parse_result.get("confidence", 1.0) < 0.3:
                invoice.status = InvoiceStatus.FAILED
                invoice.parse_error = parse_result.get("error") or "confidence too low"
                session.add(invoice)
                session.commit()
                await whatsapp.send_failure_notice(message["from"], message.get("phone_number_id"))
                return

            # 4. Populate invoice fields
            _map_parse_result_to_invoice(invoice, parse_result)

            # 5. Match party to Tally ledger
            party_match = matcher.match_party(ca_id, invoice.party_name, invoice.party_gstin)
            invoice.party_ledger_name = party_match.get("ledger_name")
            invoice.party_match_confidence = party_match.get("confidence")

            # 6. Match line items to Tally stock masters
            raw_items = parse_result.get("line_items", [])
            matched_items = matcher.match_line_items(ca_id, raw_items)

            # 7. Save line items
            for item_data in matched_items:
                line_item = LineItem(
                    invoice_id=invoice.id,
                    raw_description=item_data.get("raw_description", ""),
                    matched_item_name=item_data.get("matched_item_name"),
                    matched_item_id=item_data.get("matched_item_id"),
                    match_confidence=item_data.get("match_confidence"),
                    hsn_code=item_data.get("hsn_code"),
                    quantity=item_data.get("quantity"),
                    unit=item_data.get("unit"),
                    rate=item_data.get("rate"),
                    amount=item_data.get("amount"),
                    cgst_rate=item_data.get("cgst_rate"),
                    cgst_amount=item_data.get("cgst_amount"),
                    sgst_rate=item_data.get("sgst_rate"),
                    sgst_amount=item_data.get("sgst_amount"),
                    igst_rate=item_data.get("igst_rate"),
                    igst_amount=item_data.get("igst_amount"),
                    needs_review=item_data.get("needs_review", False),
                )
                session.add(line_item)

            invoice.status = InvoiceStatus.PENDING
            invoice.updated_at = datetime.utcnow()
            session.add(invoice)
            session.commit()

            # 8. Acknowledge sender
            await whatsapp.send_acknowledgement(
                message["from"], invoice.id, message.get("phone_number_id")
            )
            log.info("invoice_processed", invoice_id=invoice.id, ca_id=ca_id, party=invoice.party_name)

        except Exception as e:
            log.error("pipeline_error", invoice_id=invoice.id, error=str(e))
            invoice.status = InvoiceStatus.FAILED
            invoice.parse_error = str(e)
            session.add(invoice)
            session.commit()


def _map_parse_result_to_invoice(invoice: Invoice, result: dict):
    type_map = {
        "purchase_invoice": DocumentType.PURCHASE_INVOICE,
        "sales_invoice": DocumentType.SALES_INVOICE,
        "delivery_challan": DocumentType.DELIVERY_CHALLAN,
        "credit_note": DocumentType.CREDIT_NOTE,
        "debit_note": DocumentType.DEBIT_NOTE,
        "receipt": DocumentType.RECEIPT,
    }
    invoice.document_type = type_map.get(result.get("document_type", ""), DocumentType.UNKNOWN)
    invoice.invoice_number = result.get("invoice_number")
    invoice.invoice_date = result.get("invoice_date")
    invoice.party_name = result.get("party_name")
    invoice.party_gstin = result.get("party_gstin")
    invoice.subtotal = result.get("subtotal")
    invoice.total_cgst = result.get("total_cgst")
    invoice.total_sgst = result.get("total_sgst")
    invoice.total_igst = result.get("total_igst")
    invoice.total_amount = result.get("total_amount")
    invoice.narration = result.get("narration")
