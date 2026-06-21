"""
MemoryOS Query Engine.
Natural language interface translating search queries into belief trajectories.
"""
import os
import json
import numpy as np
from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from anthropic import Anthropic
from loguru import logger

# Initialize API Client
API_KEY = os.getenv("OPENROUTER_API_KEY", "mock-key")

class TrajectoryAnswer(BaseModel):
    query: str
    answer_text: str
    matched_clusters: List[str]

# --- MOCK DATA STRUCTURES FOR SYNTHETIC TESTING ---

class MockClaimCluster:
    def __init__(self, cluster_id, representative_claim_text, embedding):
        self.cluster_id = cluster_id
        self.representative_claim_text = representative_claim_text
        self.embedding = embedding

class MockStanceObservation:
    def __init__(self, date, inferred_stance, confidence, source):
        self.date = date
        self.inferred_stance = inferred_stance
        self.confidence = confidence
        self.source = source

class MockTrajectorySummary:
    def __init__(self, summary_text, contradiction_flag=None):
        self.summary_text = summary_text
        self.contradiction_flag = contradiction_flag # Gentle UI string if it exists

# Mock Database Setup
mock_clusters = [
    MockClaimCluster(
        "c_inflation", 
        "Inflation is structurally embedded in the supply chain.", 
        [0.9] * 384 # Highly synthetic embedding for "inflation"
    ),
    MockClaimCluster(
        "c_ubi", 
        "Universal Basic Income reduces labor participation.", 
        [0.1] * 384 # Highly synthetic embedding for "ubi"
    )
]

mock_db = {
    "c_inflation": {
        "observations": [
            MockStanceObservation(datetime(2026, 3, 15), "skepticism", 0.8, "NYT Macro Economics Op-Ed"),
            MockStanceObservation(datetime(2026, 6, 2), "engaged_agreement", 0.9, "Bridgewater Daily Observations")
        ],
        "trajectory": MockTrajectorySummary(
            "User initially showed skepticism toward structural inflation, but shifted strongly to agreement after extensively engaging with Bridgewater content."
        )
    },
    "c_ubi": {
        "observations": [
            MockStanceObservation(datetime(2026, 4, 10), "engaged_agreement", 0.85, "Stanford Labor Economics Paper"),
            MockStanceObservation(datetime(2026, 4, 14), "skepticism_scrutiny", 0.9, "Cato Institute Brief")
        ],
        "trajectory": MockTrajectorySummary(
            "User engaged heavily with UBI literature in April, displaying conflicting stances depending on the source.",
            contradiction_flag="I noticed your reading patterns around UBI in April took notably different positions within the span of four days—possibly worth revisiting whether your view has genuinely settled or these are still in tension."
        )
    }
}

def mock_get_embedding(text: str) -> List[float]:
    # Extremely dumb mock to force similarity hits
    if "inflation" in text.lower(): return [0.9] * 384
    if "ubi" in text.lower() or "income" in text.lower(): return [0.1] * 384
    return [0.5] * 384 # Fallback

# --- CORE LOGIC ---

def query_trajectory(user_id: str, natural_language_query: str) -> TrajectoryAnswer:
    """
    Translates a natural language query ("what do I think about X?") into a 
    trajectory-aware answer synthesized by Claude.
    """
    logger.info(f"Processing trajectory query: '{natural_language_query}'")
    
    # STEP 1: Embed query and search claim clusters
    query_emb = np.array(mock_get_embedding(natural_language_query))
    
    best_match = None
    best_sim = -1.0
    
    for cluster in mock_clusters:
        c_emb = np.array(cluster.embedding)
        sim = np.dot(query_emb, c_emb) / (np.linalg.norm(query_emb) * np.linalg.norm(c_emb))
        if sim > best_sim:
            best_sim = sim
            best_match = cluster
            
    # Handle No-History Case: Prevent forcing low-confidence matches
    if best_sim < 0.75:
        logger.warning(f"No tracked history found for query (max similarity: {best_sim:.2f})")
        return TrajectoryAnswer(
            query=natural_language_query,
            answer_text="I don't have any tracked reading history or recorded beliefs from you regarding this topic yet.",
            matched_clusters=[]
        )
        
    logger.info(f"Matched cluster '{best_match.cluster_id}' with similarity {best_sim:.2f}")
    
    # STEP 2: Retrieve full history and trajectory summaries
    cluster_data = mock_db[best_match.cluster_id]
    
    obs_text = ""
    for o in sorted(cluster_data["observations"], key=lambda x: x.date):
        obs_text += f"[{o.date.strftime('%b %Y')}] Source: {o.source} | Stance: {o.inferred_stance}\n"
        
    flag_text = ""
    if cluster_data["trajectory"].contradiction_flag:
        flag_text = f"IMPORTANT CONTRADICTION FLAG: {cluster_data['trajectory'].contradiction_flag}"
        
    # STEP 3: Claude Synthesis Prompt
    prompt = f"""
    You are MemoryOS, a personal knowledge agent. The user is asking: "{natural_language_query}"
    
    Below is the user's recorded belief trajectory regarding this topic, including specific behavioral stances they took while reading various sources over time.
    
    Synthesize a direct answer in the second person ("Your thinking on X has shifted..."). 
    Do not just list the sources. Narrativize their intellectual evolution.
    
    TONE REQUIREMENT:
    If a contradiction flag is provided below, you MUST integrate it naturally and gently into the response. Frame it curiously ("...though it's worth noting...") rather than accusatory ("...you contradicted yourself...").
    
    Trajectory Data:
    {obs_text}
    Base Summary: {cluster_data["trajectory"].summary_text}
    
    {flag_text}
    
    Output JSON exactly matching this schema:
    {{
        "answer_text": "The synthesized second-person narrative"
    }}
    """
    
    if "mock" in API_KEY.lower():
        # Fallback for synthetic execution without external network calls
        if flag_text:
            ans = f"Your thinking on {natural_language_query} seems heavily engaged but unresolved. You showed strong agreement with a Stanford Labor paper in early April, but scrutinized a Cato Institute Brief just days later. {cluster_data['trajectory'].contradiction_flag}"
        else:
            ans = f"Your thinking on {natural_language_query} has shifted from cautious skepticism in early spring (while reading NYT Op-Eds) to active agreement by June, largely after you engaged deeply with Bridgewater content."
            
        return TrajectoryAnswer(
            query=natural_language_query,
            answer_text=ans,
            matched_clusters=[best_match.cluster_id]
        )
        
    try:
        client = Anthropic(api_key=API_KEY, base_url="https://openrouter.ai/api/v1")
        response = client.messages.create(
            model="anthropic/claude-3-opus",
            max_tokens=400,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}]
        )
        data = json.loads(response.content[0].text)
        return TrajectoryAnswer(
            query=natural_language_query,
            answer_text=data.get("answer_text", "Failed to parse narrative."),
            matched_clusters=[best_match.cluster_id]
        )
    except Exception as e:
        logger.error(f"Claude synthesis failed: {e}")
        return TrajectoryAnswer(query=natural_language_query, answer_text="Synthesis failed.", matched_clusters=[])

# --- EXECUTION EXAMPLES ---

if __name__ == "__main__":
    print("\n--- MemoryOS: Trajectory Query Interface ---\n")
    
    queries = [
        # (a) Clean evolution
        "What is my current stance on inflation?",
        # (b) Detected contradiction
        "Have my views on UBI settled?",
        # (c) No-history case
        "What do I think about quantum computing?"
    ]
    
    for q in queries:
        print(f"QUERY: '{q}'")
        res = query_trajectory("user_123", q)
        print(f"RESPONSE:\n{res.answer_text}\n")
        print("-" * 50 + "\n")
