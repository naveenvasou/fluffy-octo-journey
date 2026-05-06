from sqlmodel import SQLModel, Field
from typing import Optional
from datetime import datetime


class TallyMaster(SQLModel, table=True):
    """Represents a Tally stock item or ledger master, synced from a CA's Tally instance."""
    id: Optional[int] = Field(default=None, primary_key=True)
    ca_id: str = Field(index=True)
    master_type: str  # "stock_item" | "ledger" | "unit"
    tally_id: str = Field(index=True)
    name: str
    alias: Optional[str] = None
    parent_group: Optional[str] = None
    hsn_code: Optional[str] = None
    gst_rate: Optional[float] = None
    unit_of_measure: Optional[str] = None
    opening_balance: Optional[float] = None
    is_active: bool = True
    synced_at: datetime = Field(default_factory=datetime.utcnow)
    chroma_doc_id: Optional[str] = None  # ID in ChromaDB for vector lookup


class MasterSyncJob(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    ca_id: str = Field(index=True)
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    status: str = "running"  # running | completed | failed
    items_synced: int = 0
    ledgers_synced: int = 0
    error: Optional[str] = None
