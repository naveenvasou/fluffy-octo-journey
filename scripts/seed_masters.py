"""
Seed script: loads sample Tally masters into ChromaDB for local testing.
Run: python scripts/seed_masters.py

This simulates what a CA's Tally export would look like.
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../backend"))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "../.env"))

from app.services.vector_store import upsert_masters

CA_ID = "default_ca"

SAMPLE_STOCK_ITEMS = [
    {"id": "SI001", "name": "Samsung LED TV 32 inch HD", "alias": "Samsung 32 TV", "hsn_code": "85287200", "unit": "Nos", "gst_rate": 18.0},
    {"id": "SI002", "name": "Samsung LED TV 43 inch 4K", "alias": "Samsung 43 TV", "hsn_code": "85287200", "unit": "Nos", "gst_rate": 18.0},
    {"id": "SI003", "name": "LG Refrigerator 260L Double Door", "alias": "LG Fridge 260L", "hsn_code": "84181000", "unit": "Nos", "gst_rate": 18.0},
    {"id": "SI004", "name": "Whirlpool Washing Machine 7kg", "alias": "WP WM 7kg", "hsn_code": "84501100", "unit": "Nos", "gst_rate": 18.0},
    {"id": "SI005", "name": "Bosch Power Drill 650W", "alias": "Bosch Drill", "hsn_code": "84672100", "unit": "Nos", "gst_rate": 18.0},
    {"id": "SI006", "name": "Office Chair Ergonomic", "alias": "Ergo Chair", "hsn_code": "94013000", "unit": "Nos", "gst_rate": 18.0},
    {"id": "SI007", "name": "A4 Paper Ream 500 Sheets 70gsm", "alias": "A4 Paper", "hsn_code": "48025610", "unit": "Ream", "gst_rate": 12.0},
    {"id": "SI008", "name": "Pen Drive USB 32GB", "alias": "USB 32GB", "hsn_code": "84717090", "unit": "Nos", "gst_rate": 18.0},
    {"id": "SI009", "name": "Cement OPC 53 Grade 50kg Bag", "alias": "Cement 50kg", "hsn_code": "25232110", "unit": "Bag", "gst_rate": 28.0},
    {"id": "SI010", "name": "Steel TMT Bar 10mm Fe500", "alias": "TMT 10mm", "hsn_code": "72142000", "unit": "Kg", "gst_rate": 18.0},
    {"id": "SI011", "name": "Printer Cartridge HP 680 Black", "alias": "HP 680 Black", "hsn_code": "84439920", "unit": "Nos", "gst_rate": 18.0},
    {"id": "SI012", "name": "Mineral Water Bottle 1L", "alias": "Water 1L", "hsn_code": "22011010", "unit": "Nos", "gst_rate": 12.0},
    {"id": "SI013", "name": "Laptop Dell Inspiron 15 i5", "alias": "Dell i5 Laptop", "hsn_code": "84713010", "unit": "Nos", "gst_rate": 18.0},
    {"id": "SI014", "name": "Mobile Phone Redmi Note 12", "alias": "Redmi Note 12", "hsn_code": "85171200", "unit": "Nos", "gst_rate": 12.0},
    {"id": "SI015", "name": "Electrical Cable 2.5sqmm per metre", "alias": "Wire 2.5sqmm", "hsn_code": "85444920", "unit": "Mtr", "gst_rate": 18.0},
]

SAMPLE_LEDGERS = [
    {"id": "L001", "name": "ABC Enterprises", "alias": "ABC Ent", "hsn_code": "27AABCA1234A1Z5", "unit": None, "gst_rate": None},
    {"id": "L002", "name": "Sharma Electronics Pvt Ltd", "alias": "Sharma Electronics", "hsn_code": "27AACCS5678B1Z3", "unit": None, "gst_rate": None},
    {"id": "L003", "name": "Rajesh Traders", "alias": "Rajesh", "hsn_code": "29AACFR9012C1Z1", "unit": None, "gst_rate": None},
    {"id": "L004", "name": "Mumbai Hardware Supplies", "alias": "MHS Hardware", "hsn_code": "27AABCM3456D1Z8", "unit": None, "gst_rate": None},
    {"id": "L005", "name": "Tata Steel Limited", "alias": "Tata Steel", "hsn_code": "21AAACT2727Q1ZX", "unit": None, "gst_rate": None},
    {"id": "L006", "name": "Ambuja Cement Distributors", "alias": "Ambuja Cement", "hsn_code": "24AABCA5890E1Z2", "unit": None, "gst_rate": None},
    {"id": "L007", "name": "Tech Solutions India", "alias": "Tech Solutions", "hsn_code": "07AABCT1122F1Z9", "unit": None, "gst_rate": None},
]


if __name__ == "__main__":
    print(f"Seeding stock items for CA: {CA_ID}")
    count = upsert_masters(CA_ID, "stock_item", SAMPLE_STOCK_ITEMS)
    print(f"  ✓ {count} stock items seeded")

    print(f"Seeding ledgers for CA: {CA_ID}")
    count = upsert_masters(CA_ID, "ledger", SAMPLE_LEDGERS)
    print(f"  ✓ {count} ledgers seeded")

    print("\nDone. You can now run the backend and test matching.")
