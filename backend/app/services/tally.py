"""
Tally XML generator.
Produces Tally Prime-compatible XML for Purchase/Sales vouchers and inventory entries.
Also supports direct push to Tally's HTTP server if configured.
"""
from datetime import datetime
from typing import Optional
from lxml import etree
import httpx
import structlog

from app.core.config import settings
from app.models.invoice import Invoice, LineItem, DocumentType

log = structlog.get_logger()

# Tally date format
_TALLY_DATE_FMT = "%Y%m%d"

# Voucher type mapping
_VOUCHER_TYPES = {
    DocumentType.PURCHASE_INVOICE: "Purchase",
    DocumentType.SALES_INVOICE: "Sales",
    DocumentType.DELIVERY_CHALLAN: "Delivery Note",
    DocumentType.CREDIT_NOTE: "Credit Note",
    DocumentType.DEBIT_NOTE: "Debit Note",
    DocumentType.RECEIPT: "Receipt",
}

# Purchase account ledger (typically configured per CA, hardcoded for MVP)
_PURCHASE_LEDGER = "Purchase Account"
_SALES_LEDGER = "Sales Account"
_CGST_LEDGER = "CGST"
_SGST_LEDGER = "SGST"
_IGST_LEDGER = "IGST"


def generate_voucher_xml(
    invoice: Invoice,
    line_items: list[LineItem],
    company_name: Optional[str] = None,
) -> str:
    """Generate Tally-importable XML string for the given invoice."""
    company = company_name or settings.TALLY_COMPANY_NAME or "Default"
    voucher_type = _VOUCHER_TYPES.get(invoice.document_type, "Purchase")
    is_purchase = invoice.document_type in (DocumentType.PURCHASE_INVOICE, DocumentType.RECEIPT, DocumentType.DELIVERY_CHALLAN)

    envelope = etree.Element("ENVELOPE")

    # Header
    header = etree.SubElement(envelope, "HEADER")
    etree.SubElement(header, "TALLYREQUEST").text = "Import Data"

    # Body
    body = etree.SubElement(envelope, "BODY")
    import_data = etree.SubElement(body, "IMPORTDATA")

    req_desc = etree.SubElement(import_data, "REQUESTDESC")
    etree.SubElement(req_desc, "REPORTNAME").text = "Vouchers"
    static_vars = etree.SubElement(req_desc, "STATICVARIABLES")
    etree.SubElement(static_vars, "SVCURRENTCOMPANY").text = company

    req_data = etree.SubElement(import_data, "REQUESTDATA")
    tally_msg = etree.SubElement(req_data, "TALLYMESSAGE")
    tally_msg.set("xmlns:UDF", "TallyUDF")

    # Voucher
    voucher = etree.SubElement(tally_msg, "VOUCHER")
    voucher.set("VCHTYPE", voucher_type)
    voucher.set("ACTION", "Create")

    etree.SubElement(voucher, "DATE").text = _format_date(invoice.invoice_date)
    etree.SubElement(voucher, "VOUCHERTYPENAME").text = voucher_type
    etree.SubElement(voucher, "VOUCHERNUMBER").text = invoice.invoice_number or ""
    etree.SubElement(voucher, "NARRATION").text = (
        invoice.narration or f"Auto-imported via TallySync | WhatsApp | {invoice.invoice_date or ''}"
    )
    if invoice.party_ledger_name:
        etree.SubElement(voucher, "PARTYLEDGERNAME").text = invoice.party_ledger_name

    # Ledger entries
    _add_ledger_entries(voucher, invoice, is_purchase)

    # Inventory entries (only if stock items are matched)
    matched_items = [li for li in line_items if li.matched_item_name]
    for item in matched_items:
        _add_inventory_entry(voucher, item, is_purchase)

    xml_bytes = etree.tostring(envelope, pretty_print=True, xml_declaration=True, encoding="UTF-8")
    return xml_bytes.decode("utf-8")


def _add_ledger_entries(voucher, invoice: Invoice, is_purchase: bool):
    total = invoice.total_amount or 0.0
    tax_account = _PURCHASE_LEDGER if is_purchase else _SALES_LEDGER
    party = invoice.party_ledger_name or invoice.party_name or "Unknown Party"

    # Party ledger (creditor for purchase, debtor for sales)
    party_entry = etree.SubElement(voucher, "ALLLEDGERENTRIES.LIST")
    etree.SubElement(party_entry, "LEDGERNAME").text = party
    etree.SubElement(party_entry, "ISDEEMEDPOSITIVE").text = "Yes" if is_purchase else "No"
    etree.SubElement(party_entry, "AMOUNT").text = _fmt_amount(total, positive=is_purchase)

    # Purchase/Sales account
    base_entry = etree.SubElement(voucher, "ALLLEDGERENTRIES.LIST")
    etree.SubElement(base_entry, "LEDGERNAME").text = tax_account
    etree.SubElement(base_entry, "ISDEEMEDPOSITIVE").text = "No" if is_purchase else "Yes"
    subtotal = invoice.subtotal or (total - (invoice.total_cgst or 0) - (invoice.total_sgst or 0) - (invoice.total_igst or 0))
    etree.SubElement(base_entry, "AMOUNT").text = _fmt_amount(subtotal, positive=not is_purchase)

    # Tax ledgers
    if invoice.total_cgst:
        _add_tax_entry(voucher, _CGST_LEDGER, invoice.total_cgst, is_purchase)
    if invoice.total_sgst:
        _add_tax_entry(voucher, _SGST_LEDGER, invoice.total_sgst, is_purchase)
    if invoice.total_igst:
        _add_tax_entry(voucher, _IGST_LEDGER, invoice.total_igst, is_purchase)


def _add_tax_entry(voucher, ledger_name: str, amount: float, is_purchase: bool):
    entry = etree.SubElement(voucher, "ALLLEDGERENTRIES.LIST")
    etree.SubElement(entry, "LEDGERNAME").text = ledger_name
    etree.SubElement(entry, "ISDEEMEDPOSITIVE").text = "No" if is_purchase else "Yes"
    etree.SubElement(entry, "AMOUNT").text = _fmt_amount(amount, positive=not is_purchase)


def _add_inventory_entry(voucher, item: LineItem, is_purchase: bool):
    inv_entry = etree.SubElement(voucher, "ALLINVENTORYENTRIES.LIST")
    etree.SubElement(inv_entry, "STOCKITEMNAME").text = item.matched_item_name
    etree.SubElement(inv_entry, "ISDEEMEDPOSITIVE").text = "No" if is_purchase else "Yes"

    qty = item.quantity or 1.0
    unit = item.unit or "Nos"
    rate = item.rate or 0.0
    amount = item.amount or (qty * rate)

    etree.SubElement(inv_entry, "RATE").text = f"{rate:.2f}/{unit}"
    etree.SubElement(inv_entry, "AMOUNT").text = _fmt_amount(amount, positive=not is_purchase)
    etree.SubElement(inv_entry, "ACTUALQTY").text = f"{qty} {unit}"
    etree.SubElement(inv_entry, "BILLEDQTY").text = f"{qty} {unit}"

    if item.hsn_code:
        etree.SubElement(inv_entry, "HSNCODE").text = item.hsn_code

    # Accounting allocation within the inventory entry
    alloc = etree.SubElement(inv_entry, "ACCOUNTINGALLOCATIONS.LIST")
    purchase_ledger = _PURCHASE_LEDGER if is_purchase else _SALES_LEDGER
    etree.SubElement(alloc, "LEDGERNAME").text = purchase_ledger
    etree.SubElement(alloc, "ISDEEMEDPOSITIVE").text = "No" if is_purchase else "Yes"
    etree.SubElement(alloc, "AMOUNT").text = _fmt_amount(amount, positive=not is_purchase)


async def push_to_tally(xml_content: str) -> dict:
    """
    Push XML directly to Tally's local HTTP server.
    Only works when TALLY_HOST is configured and Tally is running.
    """
    if not settings.TALLY_HOST:
        return {"success": False, "error": "TALLY_HOST not configured"}

    url = f"http://{settings.TALLY_HOST}:{settings.TALLY_PORT}"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, content=xml_content.encode("utf-8"))
            response_text = response.text
            success = "LINEERROR" not in response_text and response.status_code == 200
            return {"success": success, "response": response_text, "status_code": response.status_code}
    except Exception as e:
        log.error("tally_push_failed", error=str(e))
        return {"success": False, "error": str(e)}


def _format_date(date_str: Optional[str]) -> str:
    if not date_str:
        return datetime.utcnow().strftime(_TALLY_DATE_FMT)
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            return datetime.strptime(date_str, fmt).strftime(_TALLY_DATE_FMT)
        except ValueError:
            continue
    return datetime.utcnow().strftime(_TALLY_DATE_FMT)


def _fmt_amount(amount: float, positive: bool = True) -> str:
    val = abs(amount)
    return f"{val:.2f}" if positive else f"-{val:.2f}"
