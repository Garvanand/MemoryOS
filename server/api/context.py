"""
MemoryOS Context API.
Cross-agent integration endpoint strictly gated by synchronous user consent.
"""
from fastapi import APIRouter, HTTPException, Request
from loguru import logger
import asyncio

router = APIRouter(prefix="/api/v1/memoryos/users", tags=["Integration"])

@router.get("/{user_id}/context")
async def get_user_context(user_id: str, topic: str):
    """
    Called by external AgentOS modules (e.g. Day 07 EchoRoom, Day 29 NexusOps).
    Requires explicit, synchronous user consent per query.
    """
    logger.warning(f"External agent requested personal context for {user_id} on topic: {topic}")
    
    # In a real implementation, we would pause execution here and fire a WebSocket/Push
    # notification to the user's phone/desktop: "EchoRoom is requesting your beliefs on X. Allow?"
    # We await the user's callback.
    
    # Mocking the wait and consent for MVP
    logger.info("Awaiting explicit user consent via push notification...")
    await asyncio.sleep(1) 
    
    # Let's simulate that the user clicked "Approve"
    user_approved = True
    
    if not user_approved:
        logger.warning(f"User {user_id} DENIED context request for topic {topic}.")
        raise HTTPException(status_code=403, detail="User explicitly denied access to personal trajectory context.")
        
    logger.info(f"User {user_id} APPROVED context request for topic {topic}.")
    
    return {
        "topic": topic,
        "trajectory_summary": "In March, user believed inflation was transitory. In June, after reading 3 articles on supply-chain constrictions, behavior indicates user shifted to believing inflation is structurally embedded.",
        "stances_recorded": 4,
        "consent_status": "GRANTED_SINGLE_USE"
    }
