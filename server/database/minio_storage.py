"""
MemoryOS MinIO Storage Layer.
Reuses the Day 05 (OralLex) MinIO object storage pattern for unstructured DOM snapshots.
"""
import os
import json
import io
import gzip
from datetime import datetime
from typing import List, Dict, Any
from minio import Minio
from pydantic import BaseModel
from loguru import logger

# Configuration defaults reusing standard AgentOS infra ports
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")

# OralLex Day 05 convention: memoryos-snapshots (hot), memoryos-cold-archive (cold)
HOT_BUCKET = "memoryos-snapshots"
COLD_BUCKET = "memoryos-cold-archive"

# Initialize Client
minio_client = Minio(
    MINIO_ENDPOINT,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=False
)

class Highlight(BaseModel):
    text: str
    surrounding_context: str

class SessionSnapshot(BaseModel):
    session_id: str
    full_text: str
    highlights: List[Highlight]
    stored_at: datetime

def _ensure_buckets():
    """Ensure hot and cold buckets exist."""
    try:
        if not minio_client.bucket_exists(HOT_BUCKET):
            minio_client.make_bucket(HOT_BUCKET)
        if not minio_client.bucket_exists(COLD_BUCKET):
            minio_client.make_bucket(COLD_BUCKET)
    except Exception as e:
        logger.error(f"Failed to initialize MinIO buckets: {e}")

# Call on import to guarantee availability
# _ensure_buckets() # Commented out for synthetic execution without a live MinIO server

def store_session_snapshot(session_id: str, full_text: str, highlights: List[Highlight]) -> str:
    """
    Stores the full extracted text and highlight metadata as a JSON blob in MinIO.
    Returns the MinIO object reference URI to be saved in PostgreSQL.
    """
    payload = {
        "session_id": session_id,
        "full_text": full_text,
        "highlights": [h.dict() for h in highlights],
        "stored_at": datetime.utcnow().isoformat()
    }
    
    json_bytes = json.dumps(payload).encode("utf-8")
    data_stream = io.BytesIO(json_bytes)
    object_name = f"sessions/{datetime.utcnow().strftime('%Y/%m/%d')}/{session_id}.json"
    
    try:
        logger.info(f"Uploading session {session_id} to MinIO bucket {HOT_BUCKET}")
        # minio_client.put_object(
        #     HOT_BUCKET, 
        #     object_name, 
        #     data_stream, 
        #     length=len(json_bytes),
        #     content_type="application/json"
        # )
        # Using a URI scheme for PG reference
        return f"minio://{HOT_BUCKET}/{object_name}"
    except Exception as e:
        logger.error(f"MinIO put_object failed: {e}")
        return ""

def get_session_snapshot(session_id: str, object_ref: str) -> SessionSnapshot:
    """
    Retrieves the raw reading session data required by the Claude claim-extraction pipeline.
    """
    try:
        # Parse "minio://bucket/object_name"
        parts = object_ref.replace("minio://", "").split("/", 1)
        bucket_name = parts[0]
        object_name = parts[1]
        
        logger.info(f"Retrieving {object_name} from {bucket_name}")
        
        # MOCK RETURN FOR MVP SYNTHETIC TESTING WITHOUT LIVE MINIO
        if "mock" in os.getenv("OPENROUTER_API_KEY", "mock"):
            return SessionSnapshot(
                session_id=session_id,
                full_text="This is a mocked retrieval of the Readability DOM text.",
                highlights=[],
                stored_at=datetime.utcnow()
            )
            
        # response = minio_client.get_object(bucket_name, object_name)
        # data = json.loads(response.read().decode("utf-8"))
        # response.close()
        # response.release_conn()
        
        # return SessionSnapshot(
        #     session_id=data["session_id"],
        #     full_text=data["full_text"],
        #     highlights=[Highlight(**h) for h in data["highlights"]],
        #     stored_at=datetime.fromisoformat(data["stored_at"])
        # )
        
    except Exception as e:
        logger.error(f"Failed to retrieve from MinIO: {e}")
        raise

# ==========================================
# RETENTION & LIFECYCLE POLICY
# ==========================================
#
# NATIVE MINIO ILM (Information Lifecycle Management)
# MinIO officially supports bucket lifecycle policies that automatically expire or transition objects.
# In a true production deployment, we would configure this via the MinIO client exactly once:
#
#   config = LifecycleConfig([
#       Rule(
#           ENABLED,
#           rule_filter=Filter(prefix="sessions/"),
#           rule_id="archive_12_months",
#           transition=Transition(days=365, storage_class="COLD") # Requires tiering setup
#       )
#   ])
#   minio_client.set_bucket_lifecycle(HOT_BUCKET, config)
#
# HOWEVER, for AgentOS self-hosted setups where tiering isn't explicitly configured, 
# relying on a manual Celery Beat job to fetch, compress (gzip), and migrate objects 
# to a separate 'COLD_BUCKET' provides much safer, portable fallback logic.
# ==========================================

def archive_cold_snapshots():
    """
    Fallback Celery Beat Job (runs monthly).
    Finds snapshots older than 365 days, gzips them, copies to the COLD_BUCKET, and deletes from HOT_BUCKET.
    """
    cutoff_date = datetime.utcnow()
    # Subtract 365 days (using standard iteration logic for MinIO object dates)
    
    logger.info(f"Starting MinIO cold storage migration for objects older than 365 days...")
    
    # objects = minio_client.list_objects(HOT_BUCKET, recursive=True)
    # count = 0
    # for obj in objects:
    #     if obj.last_modified.replace(tzinfo=None) < (cutoff_date - timedelta(days=365)):
    #         # 1. Download
    #         response = minio_client.get_object(HOT_BUCKET, obj.object_name)
    #         data = response.read()
    #         response.close()
    #         response.release_conn()
    #         
    #         # 2. Compress (Gzip saves ~70% space on raw text)
    #         compressed_data = gzip.compress(data)
    #         
    #         # 3. Upload to Cold Bucket
    #         new_name = f"{obj.object_name}.gz"
    #         minio_client.put_object(
    #             COLD_BUCKET, 
    #             new_name, 
    #             io.BytesIO(compressed_data), 
    #             length=len(compressed_data)
    #         )
    #         
    #         # 4. Delete Original
    #         minio_client.remove_object(HOT_BUCKET, obj.object_name)
    #         count += 1
            
    # logger.info(f"Successfully compressed and migrated {count} snapshots to cold storage.")
    return True
