"""
MemoryOS Ingestion API.
Receives raw passive capture payloads from the Chrome extension.
"""
from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import uuid
from loguru import logger
from ..intelligence.graph import process_memory_capture

router = APIRouter(prefix="/api/v1/memoryos", tags=["Ingestion"])

class MemoryCapturePayload(BaseModel):
    url: str
    title: str
    dwell_time_seconds: int
    scroll_depth_pct: float
    highlights: List[str]
    raw_text: str

@router.post("/ingest")
async def ingest_session(payload: MemoryCapturePayload, background_tasks: BackgroundTasks):
    """
    Receives passive reading sessions. 
    Kicks off the LangGraph trajectory threading pipeline asynchronously.
    """
    logger.info(f"Received memory capture for {payload.url} (Dwell: {payload.dwell_time_seconds}s)")
    
    # Generate a unique session ID
    session_id = str(uuid.uuid4())
    
    # In production, we'd save the raw_text to MinIO/S3 and save a CapturedSession to DB here.
    # For MVP, we pass the text directly into the graph processing.
    
    # Kick off asynchronous processing
    background_tasks.add_task(process_memory_capture, session_id, payload.dict())
    
    return {"status": "accepted", "session_id": session_id}
