"""
Tally master management: upload, sync, and query item/ledger masters.
CAs upload their Tally master export (JSON/CSV) here, which gets ingested into ChromaDB.
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, BackgroundTasks
from sqlmodel import Session, select
from typing import List, Optional
from datetime import datetime
import json
import csv
import io

from app.core.database import get_session
from app.models.master import TallyMaster, MasterSyncJob
from app.services.vector_store import upsert_masters, collection_count, delete_ca_collection

router = APIRouter()


@router.post("/upload")
async def upload_masters(
    file: UploadFile = File(...),
    ca_id: str = Query(default="default_ca"),
    master_type: str = Query(default="stock_item"),  # stock_item | ledger
    background_tasks: BackgroundTasks = BackgroundTasks(),
    session: Session = Depends(get_session),
):
    """
    Upload Tally master export file (JSON or CSV).

    Expected JSON format (array of objects):
    [{"id": "...", "name": "...", "alias": "...", "hsn_code": "...", "unit": "...", "gst_rate": 18.0}]

    CSV: headers matching the JSON keys above.
    """
    content = await file.read()

    if file.filename.endswith(".json"):
        try:
            masters = json.loads(content)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid JSON file")
    elif file.filename.endswith(".csv"):
        masters = _parse_csv(content.decode("utf-8"))
    else:
        raise HTTPException(status_code=400, detail="Only .json and .csv files supported")

    if not isinstance(masters, list) or not masters:
        raise HTTPException(status_code=400, detail="File must contain a non-empty array of masters")

    # Create sync job
    job = MasterSyncJob(ca_id=ca_id, status="running")
    session.add(job)
    session.commit()
    session.refresh(job)

    background_tasks.add_task(_sync_masters, ca_id, master_type, masters, job.id)

    return {"job_id": job.id, "count": len(masters), "status": "syncing"}


@router.post("/sync-direct")
async def sync_masters_direct(
    masters: List[dict],
    ca_id: str = Query(default="default_ca"),
    master_type: str = Query(default="stock_item"),
    session: Session = Depends(get_session),
):
    """Sync masters directly via JSON body (for programmatic Tally connector use)."""
    if not masters:
        raise HTTPException(status_code=400, detail="Empty masters list")

    count = upsert_masters(ca_id, master_type, masters)

    # Upsert to SQL too
    for m in masters:
        existing = session.exec(
            select(TallyMaster).where(
                TallyMaster.ca_id == ca_id,
                TallyMaster.tally_id == m["id"],
                TallyMaster.master_type == master_type,
            )
        ).first()

        if existing:
            existing.name = m["name"]
            existing.alias = m.get("alias")
            existing.hsn_code = m.get("hsn_code")
            existing.unit_of_measure = m.get("unit")
            existing.gst_rate = m.get("gst_rate")
            existing.synced_at = datetime.utcnow()
            session.add(existing)
        else:
            session.add(TallyMaster(
                ca_id=ca_id,
                master_type=master_type,
                tally_id=m["id"],
                name=m["name"],
                alias=m.get("alias"),
                hsn_code=m.get("hsn_code"),
                unit_of_measure=m.get("unit"),
                gst_rate=m.get("gst_rate"),
            ))

    session.commit()
    return {"synced": count, "master_type": master_type}


@router.get("/stats")
def master_stats(ca_id: str = Query(default="default_ca"), session: Session = Depends(get_session)):
    stock_count = collection_count(ca_id, "stock_item")
    ledger_count = collection_count(ca_id, "ledger")
    last_sync = session.exec(
        select(MasterSyncJob)
        .where(MasterSyncJob.ca_id == ca_id, MasterSyncJob.status == "completed")
        .order_by(MasterSyncJob.completed_at.desc())
    ).first()

    return {
        "stock_items": stock_count,
        "ledgers": ledger_count,
        "last_synced": last_sync.completed_at if last_sync else None,
    }


@router.delete("/reset")
def reset_masters(
    ca_id: str = Query(default="default_ca"),
    master_type: Optional[str] = None,
    session: Session = Depends(get_session),
):
    """Delete all master embeddings for a CA (use before a full re-sync)."""
    types = [master_type] if master_type else ["stock_item", "ledger"]
    for t in types:
        delete_ca_collection(ca_id, t)
    return {"deleted": types}


async def _sync_masters(ca_id: str, master_type: str, masters: list, job_id: int):
    from app.core.database import engine
    from sqlmodel import Session

    with Session(engine) as session:
        job = session.get(MasterSyncJob, job_id)
        try:
            count = upsert_masters(ca_id, master_type, masters)

            for m in masters:
                existing = session.exec(
                    select(TallyMaster).where(
                        TallyMaster.ca_id == ca_id,
                        TallyMaster.tally_id == str(m.get("id", m.get("name"))),
                        TallyMaster.master_type == master_type,
                    )
                ).first()
                if not existing:
                    session.add(TallyMaster(
                        ca_id=ca_id,
                        master_type=master_type,
                        tally_id=str(m.get("id", m.get("name"))),
                        name=m["name"],
                        alias=m.get("alias"),
                        hsn_code=m.get("hsn_code"),
                        unit_of_measure=m.get("unit"),
                        gst_rate=m.get("gst_rate"),
                    ))

            if job:
                job.status = "completed"
                job.completed_at = datetime.utcnow()
                if master_type == "stock_item":
                    job.items_synced = count
                else:
                    job.ledgers_synced = count
                session.add(job)
            session.commit()
        except Exception as e:
            if job:
                job.status = "failed"
                job.error = str(e)
                session.add(job)
                session.commit()


def _parse_csv(content: str) -> list:
    reader = csv.DictReader(io.StringIO(content))
    return [row for row in reader]
