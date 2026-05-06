"""
WhatsApp Business API client.
Handles webhook verification, message parsing, media download, and reply sending.
"""
import os
import hashlib
import hmac
from pathlib import Path
from typing import Optional
import httpx
import aiofiles
import structlog

from app.core.config import settings

log = structlog.get_logger()

MEDIA_DIR = Path("./media")
MEDIA_DIR.mkdir(exist_ok=True)

_WA_BASE = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}"


def verify_webhook_signature(payload: bytes, x_hub_signature: str) -> bool:
    """Verify Meta's webhook HMAC-SHA256 signature."""
    if not x_hub_signature.startswith("sha256="):
        return False
    expected = hmac.new(
        settings.WHATSAPP_ACCESS_TOKEN.encode(),
        payload,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(x_hub_signature[7:], expected)


def parse_incoming_message(payload: dict) -> Optional[dict]:
    """
    Extract the first actionable message from a WhatsApp webhook payload.
    Returns a normalized message dict or None if not processable.
    """
    try:
        entry = payload["entry"][0]
        changes = entry["changes"][0]
        value = changes["value"]
        messages = value.get("messages")
        if not messages:
            return None

        msg = messages[0]
        from_number = msg.get("from")
        msg_id = msg.get("id")
        msg_type = msg.get("type")

        if msg_type == "image":
            image_data = msg.get("image", {})
            return {
                "type": "image",
                "message_id": msg_id,
                "from": from_number,
                "media_id": image_data.get("id"),
                "mime_type": image_data.get("mime_type", "image/jpeg"),
                "caption": image_data.get("caption"),
                "phone_number_id": value.get("metadata", {}).get("phone_number_id"),
            }
        elif msg_type == "document":
            doc_data = msg.get("document", {})
            return {
                "type": "document",
                "message_id": msg_id,
                "from": from_number,
                "media_id": doc_data.get("id"),
                "mime_type": doc_data.get("mime_type"),
                "filename": doc_data.get("filename"),
                "phone_number_id": value.get("metadata", {}).get("phone_number_id"),
            }
        elif msg_type == "text":
            return {
                "type": "text",
                "message_id": msg_id,
                "from": from_number,
                "text": msg.get("text", {}).get("body", ""),
                "phone_number_id": value.get("metadata", {}).get("phone_number_id"),
            }
    except (KeyError, IndexError) as e:
        log.warning("webhook_parse_error", error=str(e))
    return None


async def download_media(media_id: str, mime_type: str = "image/jpeg") -> Optional[str]:
    """
    Download WhatsApp media by ID and save to disk.
    Returns the local file path.
    """
    ext = _mime_to_ext(mime_type)
    file_path = MEDIA_DIR / f"{media_id}{ext}"

    if file_path.exists():
        return str(file_path)

    headers = {"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"}

    async with httpx.AsyncClient() as client:
        # Step 1: Get the download URL
        url_response = await client.get(
            f"{_WA_BASE}/{media_id}",
            headers=headers,
        )
        if url_response.status_code != 200:
            log.error("media_url_fetch_failed", media_id=media_id, status=url_response.status_code)
            return None

        download_url = url_response.json().get("url")
        if not download_url:
            return None

        # Step 2: Download the actual media
        media_response = await client.get(download_url, headers=headers)
        if media_response.status_code != 200:
            log.error("media_download_failed", media_id=media_id)
            return None

    async with aiofiles.open(file_path, "wb") as f:
        await f.write(media_response.content)

    log.info("media_downloaded", media_id=media_id, path=str(file_path))
    return str(file_path)


async def send_text_message(to: str, text: str, phone_number_id: Optional[str] = None) -> bool:
    """Send a text reply to a WhatsApp number."""
    pid = phone_number_id or settings.WHATSAPP_PHONE_NUMBER_ID
    if not pid or not settings.WHATSAPP_ACCESS_TOKEN:
        log.warning("whatsapp_not_configured")
        return False

    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text},
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{_WA_BASE}/{pid}/messages",
            json=payload,
            headers={"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"},
        )

    success = response.status_code == 200
    if not success:
        log.error("whatsapp_send_failed", to=to, status=response.status_code, body=response.text)
    return success


async def send_acknowledgement(to: str, invoice_id: int, phone_number_id: Optional[str] = None):
    """Send confirmation that invoice was received and is being processed."""
    await send_text_message(
        to,
        f"✅ Invoice received (#{invoice_id}). Your CA will review it shortly. You'll be notified once it's processed.",
        phone_number_id,
    )


async def send_failure_notice(to: str, phone_number_id: Optional[str] = None):
    """Notify sender that the image could not be parsed."""
    await send_text_message(
        to,
        "⚠️ We couldn't read this document clearly. Please send a clearer photo with the full invoice visible.",
        phone_number_id,
    )


def _mime_to_ext(mime_type: str) -> str:
    return {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "application/pdf": ".pdf",
    }.get(mime_type, ".jpg")
