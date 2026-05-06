"""
Invoice parser: takes an image (WhatsApp photo of receipt/challan/invoice)
and extracts structured data using Claude's vision capability.
"""
import base64
import json
import re
from pathlib import Path
from typing import Optional
import anthropic
import structlog
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings

log = structlog.get_logger()

EXTRACTION_PROMPT = """You are an expert Indian accounting assistant. Analyze this document image and extract all financial data precisely.

The document may be a:
- Purchase/Sales Invoice (GST invoice with GSTIN, HSN codes, tax breakup)
- Delivery Challan (no tax, just items delivered)
- Receipt/Bill (informal, possibly handwritten)
- Credit/Debit Note

Return a JSON object with this exact structure (use null for missing fields):

{
  "document_type": "purchase_invoice|sales_invoice|delivery_challan|credit_note|debit_note|receipt|unknown",
  "invoice_number": "string or null",
  "invoice_date": "DD/MM/YYYY or null",
  "party_name": "exact name as written",
  "party_gstin": "15-char GSTIN or null",
  "party_address": "string or null",
  "subtotal": numeric or null,
  "total_cgst": numeric or null,
  "total_sgst": numeric or null,
  "total_igst": numeric or null,
  "total_amount": numeric (final payable amount),
  "narration": "brief one-line description of the purchase",
  "line_items": [
    {
      "raw_description": "exactly as written in document",
      "hsn_code": "string or null",
      "quantity": numeric or null,
      "unit": "Nos/Kg/Mtr/Box/Pcs/Ltr etc or null",
      "rate": numeric or null,
      "amount": numeric or null,
      "cgst_rate": numeric (percentage) or null,
      "cgst_amount": numeric or null,
      "sgst_rate": numeric or null,
      "sgst_amount": numeric or null,
      "igst_rate": numeric or null,
      "igst_amount": numeric or null
    }
  ],
  "confidence": 0.0-1.0,
  "parse_notes": "any ambiguities, illegible parts, or assumptions made"
}

Critical rules:
1. Extract item descriptions EXACTLY as written — do not normalize or clean them. The matching system will handle normalization.
2. If the image is blurry or partially readable, extract what you can and note it in parse_notes.
3. For handwritten documents, be conservative — if unsure, use null rather than guessing.
4. GSTIN format: 2-digit state code + 10-char PAN + 1-digit entity + Z + 1-char checksum (15 chars total).
5. Always extract total_amount even if you must sum line items.
6. Return ONLY the JSON object, no markdown, no explanation."""


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
async def parse_invoice_image(image_path: str, ca_id: str) -> dict:
    """
    Parse an invoice image and return structured data.
    Uses claude-haiku for speed/cost; falls back to claude-sonnet for low-confidence results.
    """
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

    image_data = _encode_image(image_path)
    media_type = _detect_media_type(image_path)

    log.info("parsing_invoice", ca_id=ca_id, image_path=image_path, model=settings.PARSE_MODEL)

    response = client.messages.create(
        model=settings.PARSE_MODEL,
        max_tokens=2048,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": image_data,
                        },
                    },
                    {"type": "text", "text": EXTRACTION_PROMPT},
                ],
            }
        ],
    )

    raw_text = response.content[0].text
    result = _safe_parse_json(raw_text)

    # If confidence is low, retry with the stronger model
    if result.get("confidence", 1.0) < 0.5 and settings.PARSE_MODEL != settings.REVIEW_MODEL:
        log.info("low_confidence_retry", confidence=result.get("confidence"), ca_id=ca_id)
        return await _reparse_with_strong_model(client, image_data, media_type, ca_id)

    log.info(
        "parse_complete",
        ca_id=ca_id,
        party=result.get("party_name"),
        items=len(result.get("line_items", [])),
        confidence=result.get("confidence"),
    )
    return result


async def _reparse_with_strong_model(client, image_data: str, media_type: str, ca_id: str) -> dict:
    response = client.messages.create(
        model=settings.REVIEW_MODEL,
        max_tokens=2048,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {"type": "base64", "media_type": media_type, "data": image_data},
                    },
                    {"type": "text", "text": EXTRACTION_PROMPT},
                ],
            }
        ],
    )
    return _safe_parse_json(response.content[0].text)


def _encode_image(image_path: str) -> str:
    with open(image_path, "rb") as f:
        return base64.standard_b64encode(f.read()).decode("utf-8")


def _detect_media_type(image_path: str) -> str:
    ext = Path(image_path).suffix.lower()
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }.get(ext, "image/jpeg")


def _safe_parse_json(text: str) -> dict:
    """Extract JSON from LLM response, handling markdown code blocks."""
    text = text.strip()
    # Strip markdown code fences
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find JSON object in the text
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
    return {"error": "parse_failed", "raw": text, "confidence": 0.0, "line_items": []}
