import pytest
from server.database.deletion import delete_user_data, MOCK_POSTGRES, MOCK_CHROMA, MOCK_MINIO, DeletionVerificationError

def reset_mock_state():
    """Resets the mock databases to their initial state for testing."""
    MOCK_POSTGRES.clear()
    MOCK_POSTGRES.update({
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
    })
    MOCK_CHROMA.clear()
    MOCK_CHROMA.update({
        "e1_vec": [0.1, 0.2, 0.3]
    })
    MOCK_MINIO.clear()
    MOCK_MINIO.update({
        "minio://hot/s1.json": '{"text": "mock"}',
        "minio://hot/s2.json": '{"text": "mock"}',
        "minio://hot/s3.json": '{"text": "mock"}'
    })

def test_delete_user_data_all_scope():
    """Tests 100% verified removal for the 'all' scope."""
    reset_mock_state()
    
    # Pre-condition checks
    assert "e1_vec" in MOCK_CHROMA
    assert "minio://hot/s1.json" in MOCK_MINIO
    assert any(s["id"] == "s1" for s in MOCK_POSTGRES["captured_sessions"])
    
    # Execute hard delete for User 1
    result = delete_user_data("u1", "all")
    
    # Post-condition checks
    assert result is True
    
    # MinIO
    assert "minio://hot/s1.json" not in MOCK_MINIO
    assert "minio://hot/s2.json" not in MOCK_MINIO
    assert "minio://hot/s3.json" in MOCK_MINIO # User 2's data survives!
    
    # ChromaDB
    assert "e1_vec" not in MOCK_CHROMA
    
    # PostgreSQL
    remaining_sessions = [s["id"] for s in MOCK_POSTGRES["captured_sessions"]]
    assert "s1" not in remaining_sessions
    assert "s2" not in remaining_sessions
    assert "s3" in remaining_sessions # User 2 survives
    
    assert len(MOCK_POSTGRES["claim_clusters"]) == 0
    assert len(MOCK_POSTGRES["extracted_claims"]) == 0
    assert len(MOCK_POSTGRES["stance_observations"]) == 0
    assert len(MOCK_POSTGRES["trajectories"]) == 0

def test_delete_user_data_domain_scope():
    """Tests 100% verified removal for a specific domain scope."""
    reset_mock_state()
    
    # Delete only domain.com for user 1 (Should delete s1, keep s2)
    result = delete_user_data("u1", "domain", "domain.com")
    assert result is True
    
    # MinIO
    assert "minio://hot/s1.json" not in MOCK_MINIO # Deleted
    assert "minio://hot/s2.json" in MOCK_MINIO # Kept (other.com)
    assert "minio://hot/s3.json" in MOCK_MINIO # Kept (user 2)
    
    # Chroma & Postgres
    assert "e1_vec" not in MOCK_CHROMA # Tied to s1
    assert len(MOCK_POSTGRES["stance_observations"]) == 0 # Tied to s1
    
    # Clusters remain because scope is 'domain', not 'all' or 'claim_cluster'
    assert len(MOCK_POSTGRES["claim_clusters"]) == 1



# Direct simulation of verification failure
def test_verification_failure_trapped():
    from server.database.deletion import MOCK_POSTGRES, MOCK_CHROMA, MOCK_MINIO, delete_user_data, DeletionVerificationError
    reset_mock_state()
    
    # Temporarily override the dictionary 'del' behavior by replacing the global MOCK_CHROMA 
    # with an object that ignores deletion.
    class UndeletableDict(dict):
        def __delitem__(self, key):
            pass # Fail to delete!
            
    import server.database.deletion as deletion_module
    deletion_module.MOCK_CHROMA = UndeletableDict({"e1_vec": [0.1]})
    
    with pytest.raises(DeletionVerificationError) as excinfo:
        deletion_module.delete_user_data("u1", "all")
        
    assert "Verification Failed: ChromaDB vector e1_vec still exists!" in str(excinfo.value)
    
    # Restore
    deletion_module.MOCK_CHROMA = {}
