"""
Quick test: parse a local invoice image and print the result.
Run: python scripts/test_parser.py path/to/invoice.jpg

Requires ANTHROPIC_API_KEY in .env
"""
import sys
import os
import asyncio
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../backend"))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "../.env"))

from app.services.parser import parse_invoice_image
from app.services.matcher import match_line_items, match_party


async def main(image_path: str):
    ca_id = "default_ca"

    print(f"\n{'='*60}")
    print(f"Parsing: {image_path}")
    print(f"{'='*60}\n")

    result = await parse_invoice_image(image_path, ca_id)

    print("📄 Parsed Data:")
    print(json.dumps(result, indent=2, default=str))

    if result.get("line_items"):
        print(f"\n{'='*60}")
        print("🔍 Matching line items to Tally masters...")
        print(f"{'='*60}\n")
        matched = match_line_items(ca_id, result["line_items"])
        for item in matched:
            status = "✅" if item.get("matched_item_name") and not item.get("needs_review") else "⚠️ "
            print(f"{status} '{item['raw_description']}'")
            print(f"   → {item.get('matched_item_name') or 'NO MATCH'} (confidence: {item.get('match_confidence', 0):.1%})")

    if result.get("party_name"):
        print(f"\n{'='*60}")
        print("🏢 Matching party to Tally ledger...")
        print(f"{'='*60}\n")
        party = match_party(ca_id, result["party_name"], result.get("party_gstin"))
        print(f"Party: '{result['party_name']}'")
        print(f"  → Ledger: {party.get('ledger_name')} (confidence: {party.get('confidence', 0):.1%})")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_parser.py <image_path>")
        sys.exit(1)
    asyncio.run(main(sys.argv[1]))
