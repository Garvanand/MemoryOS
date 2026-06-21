"""
MemoryOS Claim Clustering.
Matches newly extracted claims against ChromaDB with Claude confirmation.
"""
import chromadb
from typing import Optional
from loguru import logger
import os
from anthropic import Anthropic

# Initialize ChromaDB client (mocking http for MVP)
# client = chromadb.HttpClient(host='chromadb', port=8000)
# collection = client.get_or_create_collection(name="memoryos_claims", metadata={"hnsw:space": "cosine"})

def confirm_cluster_match_claude(claim_a: str, claim_b: str) -> bool:
    """
    Uses Claude to evaluate borderline cosine similarity matches (0.75 - 0.90).
    Prevents silent merging of related but distinct claims.
    """
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key or "mock" in api_key.lower():
        return False # Safely default to new cluster
        
    try:
        client = Anthropic(api_key=api_key, base_url="https://openrouter.ai/api/v1")
        prompt = f"""
        Evaluate these two claims. Are they stating the exact same underlying thesis?
        Return ONLY 'YES' or 'NO'.
        
        Claim 1: {claim_a}
        Claim 2: {claim_b}
        """
        response = client.messages.create(
            model="anthropic/claude-3-opus",
            max_tokens=10,
            messages=[{"role": "user", "content": prompt}]
        )
        return "yes" in response.content[0].text.lower()
    except Exception as e:
        logger.error(f"Claude confirmation failed: {e}")
        return False

def thread_claim_into_cluster(claim_text: str) -> str:
    """
    Matches a claim against ChromaDB. Returns the canonical cluster ID,
    or spawns a new one if no match is found.
    """
    logger.info(f"Threading claim: {claim_text[:50]}...")
    
    # MOCK LOGIC FOR MVP WITHOUT RUNNING CHROMA
    # 1. results = collection.query(query_texts=[claim_text], n_results=1)
    # 2. distance = results['distances'][0][0] # cosine distance
    
    # Mocking distance for demonstration
    distance = 0.15 # corresponds to 0.85 similarity
    closest_cluster_id = "cluster_mock_123"
    representative_text = "Inflation is structurally embedded in the supply chain."
    
    similarity = 1.0 - distance
    
    if similarity > 0.90:
        logger.info("High confidence match. Auto-merging.")
        return closest_cluster_id
    elif similarity > 0.75:
        logger.info("Borderline match. Requesting Claude confirmation.")
        is_match = confirm_cluster_match_claude(claim_text, representative_text)
        if is_match:
            logger.info("Claude confirmed match.")
            return closest_cluster_id
            
    logger.info("No match. Spawning new claim cluster.")
    return "cluster_new_456" # Return new uuid
