"""
Matcher: takes parsed line items and finds the best Tally master for each.
Also matches party names to Tally ledger masters.
"""
from typing import List, Optional
import structlog

from app.core.config import settings
from app.services.vector_store import query_masters
from app.models.invoice import LineItem

log = structlog.get_logger()


def match_line_items(ca_id: str, line_items: List[dict]) -> List[dict]:
    """
    For each parsed line item, find the best matching Tally stock item.
    Adds matched_item_name, matched_item_id, match_confidence, needs_review to each item.
    """
    results = []
    for item in line_items:
        raw_desc = item.get("raw_description", "")
        if not raw_desc:
            item["needs_review"] = True
            results.append(item)
            continue

        # Build richer query: include HSN code hint if available
        query = raw_desc
        if item.get("hsn_code"):
            query = f"{raw_desc} HSN:{item['hsn_code']}"

        matches = query_masters(ca_id, "stock_item", query)

        if matches and matches[0]["confidence"] >= settings.MATCH_CONFIDENCE_THRESHOLD:
            best = matches[0]
            item["matched_item_name"] = best["name"]
            item["matched_item_id"] = best["tally_id"]
            item["match_confidence"] = best["confidence"]
            item["needs_review"] = best["confidence"] < 0.90  # Flag borderline matches for review
            # Backfill HSN and unit from master if not present in parsed data
            if not item.get("hsn_code") and best.get("hsn_code"):
                item["hsn_code"] = best["hsn_code"]
            if not item.get("unit") and best.get("unit"):
                item["unit"] = best["unit"]
        else:
            # No confident match — flag for manual CA review
            item["matched_item_name"] = None
            item["matched_item_id"] = None
            item["match_confidence"] = matches[0]["confidence"] if matches else 0.0
            item["needs_review"] = True
            item["_top_suggestions"] = matches[:3]  # Pass suggestions to frontend

        log.info(
            "item_matched",
            ca_id=ca_id,
            raw=raw_desc,
            matched=item.get("matched_item_name"),
            confidence=item.get("match_confidence"),
            needs_review=item.get("needs_review"),
        )
        results.append(item)

    return results


def match_party(ca_id: str, party_name: str, party_gstin: Optional[str] = None) -> dict:
    """
    Find the best matching Tally ledger for the party (supplier/customer).
    Tries GSTIN match first (exact), then fuzzy name match.
    """
    if not party_name:
        return {"ledger_name": None, "confidence": 0.0, "needs_review": True}

    # Try GSTIN-based exact match first
    if party_gstin:
        gstin_matches = query_masters(ca_id, "ledger", party_gstin)
        if gstin_matches and gstin_matches[0]["confidence"] > 0.95:
            return {
                "ledger_name": gstin_matches[0]["name"],
                "ledger_id": gstin_matches[0]["tally_id"],
                "confidence": gstin_matches[0]["confidence"],
                "needs_review": False,
            }

    # Fuzzy name match
    name_matches = query_masters(ca_id, "ledger", party_name)
    if name_matches and name_matches[0]["confidence"] >= settings.MATCH_CONFIDENCE_THRESHOLD:
        best = name_matches[0]
        return {
            "ledger_name": best["name"],
            "ledger_id": best["tally_id"],
            "confidence": best["confidence"],
            "needs_review": best["confidence"] < 0.90,
        }

    return {
        "ledger_name": party_name,  # Use raw name as fallback
        "ledger_id": None,
        "confidence": name_matches[0]["confidence"] if name_matches else 0.0,
        "needs_review": True,
        "_suggestions": name_matches[:3] if name_matches else [],
    }


def learn_from_correction(
    ca_id: str,
    raw_description: str,
    corrected_tally_id: str,
    corrected_name: str,
    master_type: str = "stock_item",
):
    """
    When a CA corrects a match, we store the correction by upserting the mapping
    back into ChromaDB with a synthetic alias that includes the raw description.
    This improves future matching for this CA's terminology.
    """
    from app.services.vector_store import upsert_masters
    # Create an alias entry combining the raw description with the correct item
    upsert_masters(ca_id, master_type, [{
        "id": f"{corrected_tally_id}_alias_{hash(raw_description) & 0xFFFF}",
        "name": corrected_name,
        "alias": raw_description,  # The colloquial name now maps to correct item
        "hsn_code": None,
        "unit": None,
    }])
    log.info(
        "correction_learned",
        ca_id=ca_id,
        raw=raw_description,
        corrected_to=corrected_name,
    )
