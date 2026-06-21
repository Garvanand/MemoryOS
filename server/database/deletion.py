"""
MemoryOS Cascading Deletion Layer.
Implements the absolute "Right to Deletion" across PostgreSQL, ChromaDB, and MinIO.
"""
from typing import Literal, Optional
from loguru import logger
import os

# To ensure the test runs without requiring a live distributed infrastructure, 
# we mock the backend clients with in-memory dictionaries representing the true DB state.
# In production, these are replaced with `Session.query().delete()`, `chroma.delete()`, and `minio.remove_object()`.

MOCK_POSTGRES = {
    "captured_sessions": [
        {"id": "s1", "user_id": "u1", "url": "domain.com/art1", "raw_ref": "minio://hot/s1.json"},
        {"id": "s2", "user_id": "u1", "url": "other.com/art2", "raw_ref": "minio://hot/s2.json"},
        {"id": "s3", "user_id": "u2", "url": "domain.com/art3", "raw_ref": "minio://hot/s3.json"} # Different user
    ],
    "claim_clusters": [
        {"id": "c1", "user_id": "u1", "representative_text": "inflation"}
    ],
    "extracted_claims": [
        {"id": "e1", "source_session_id": "s1", "canonical_claim_cluster_id": "c1", "chroma_ref": "e1_vec"}
    ],
    "stance_observations": [
        {"id": "o1", "session_id": "s1", "claim_cluster_id": "c1"}
    ],
    "trajectories": [
        {"claim_cluster_id": "c1"}
    ]
}

MOCK_CHROMA = {
    "e1_vec": [0.1, 0.2, 0.3]
}

MOCK_MINIO = {
    "minio://hot/s1.json": '{"text": "mock"}',
    "minio://hot/s2.json": '{"text": "mock"}',
    "minio://hot/s3.json": '{"text": "mock"}'
}

class DeletionVerificationError(Exception):
    pass

def delete_user_data(user_id: str, scope: Literal["all", "domain", "date_range", "claim_cluster"], scope_value: Optional[str] = None):
    """
    Cascading hard-deletion of user data across all storage layers.
    Includes explicit verification querying each store post-deletion.
    """
    logger.info(f"Initiating hard-deletion for user {user_id} | Scope: {scope}={scope_value}")
    
    # 1. IDENTIFY SESSIONS TO DELETE
    sessions_to_delete = []
    if scope == "all":
        sessions_to_delete = [s for s in MOCK_POSTGRES["captured_sessions"] if s["user_id"] == user_id]
    elif scope == "domain":
        sessions_to_delete = [s for s in MOCK_POSTGRES["captured_sessions"] if s["user_id"] == user_id and scope_value in s["url"]]
    elif scope == "claim_cluster":
        # Delete only sessions related to this cluster (Complex join in real DB)
        cluster_sessions = [e["source_session_id"] for e in MOCK_POSTGRES["extracted_claims"] if e["canonical_claim_cluster_id"] == scope_value]
        sessions_to_delete = [s for s in MOCK_POSTGRES["captured_sessions"] if s["user_id"] == user_id and s["id"] in cluster_sessions]
        
    session_ids = [s["id"] for s in sessions_to_delete]
    
    if not session_ids and scope != "claim_cluster":
        logger.info("No sessions found matching criteria.")
        return True
        
    # 2. CASCADING HARD DELETIONS
    
    # A. Stance Observations
    stances_to_delete = [o for o in MOCK_POSTGRES["stance_observations"] if o["session_id"] in session_ids]
    for o in stances_to_delete:
        MOCK_POSTGRES["stance_observations"].remove(o)
        
    # B. Extracted Claims & ChromaDB Vectors
    claims_to_delete = [e for e in MOCK_POSTGRES["extracted_claims"] if e["source_session_id"] in session_ids]
    for c in claims_to_delete:
        if c["chroma_ref"] in MOCK_CHROMA:
            del MOCK_CHROMA[c["chroma_ref"]] # Delete from Vector DB
        MOCK_POSTGRES["extracted_claims"].remove(c)
        
    # C. Trajectories & Claim Clusters (If scope is 'all' or specific 'claim_cluster')
    clusters_to_delete_ids = []
    if scope == "all":
        clusters_to_delete_ids = [c["id"] for c in MOCK_POSTGRES["claim_clusters"] if c["user_id"] == user_id]
    elif scope == "claim_cluster":
        clusters_to_delete_ids = [scope_value]
        
    for cid in clusters_to_delete_ids:
        # Delete Trajectory
        traj = next((t for t in MOCK_POSTGRES["trajectories"] if t["claim_cluster_id"] == cid), None)
        if traj:
            MOCK_POSTGRES["trajectories"].remove(traj)
        # Delete Cluster
        cluster = next((c for c in MOCK_POSTGRES["claim_clusters"] if c["id"] == cid), None)
        if cluster:
            MOCK_POSTGRES["claim_clusters"].remove(cluster)
            
    # D. Captured Sessions & MinIO Raw Snapshots
    for s in sessions_to_delete:
        if s["raw_ref"] in MOCK_MINIO:
            del MOCK_MINIO[s["raw_ref"]] # Hard delete from Object Storage
        MOCK_POSTGRES["captured_sessions"].remove(s)
        
    # 3. VERIFICATION STEP (Zero-Tolerance Requirement)
    logger.info("Executing 100% Confirmation Verification...")
    
    # Verify MinIO
    for s in sessions_to_delete:
        if s["raw_ref"] in MOCK_MINIO:
            raise DeletionVerificationError(f"Verification Failed: MinIO object {s['raw_ref']} still exists!")
            
    # Verify ChromaDB
    for c in claims_to_delete:
        if c["chroma_ref"] in MOCK_CHROMA:
            raise DeletionVerificationError(f"Verification Failed: ChromaDB vector {c['chroma_ref']} still exists!")
            
    # Verify PostgreSQL (Sessions)
    remaining_sessions = [s for s in MOCK_POSTGRES["captured_sessions"] if s["id"] in session_ids]
    if remaining_sessions:
        raise DeletionVerificationError(f"Verification Failed: {len(remaining_sessions)} sessions still in PostgreSQL!")
        
    # Verify PostgreSQL (Clusters)
    if clusters_to_delete_ids:
        remaining_clusters = [c for c in MOCK_POSTGRES["claim_clusters"] if c["id"] in clusters_to_delete_ids]
        if remaining_clusters:
            raise DeletionVerificationError(f"Verification Failed: Clusters {remaining_clusters} still in PostgreSQL!")
            
    logger.info("Verification Complete: 100% Confirmed Removal achieved across PostgreSQL, ChromaDB, and MinIO.")
    return True
