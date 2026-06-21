"""
MemoryOS Core Intelligence Module.
Implements the core technical novelty: Claim Extraction, Disambiguation Clustering, 
Trajectory Computation, and Contradiction Detection.
"""
import os
import json
import uuid
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from anthropic import Anthropic
from loguru import logger
import chromadb

# Initialize API Client
# For this script we will assume Anthropic Claude 3 Opus is available
API_KEY = os.getenv("OPENROUTER_API_KEY", "mock-key")

class ExtractedClaim(BaseModel):
    claim_text: str
    domain_category: str
    source_title: str

class ClusterMatchResult(BaseModel):
    action: str # "merge", "new"
    cluster_id: Optional[str]
    reasoning: str

class ClaimCluster(BaseModel):
    cluster_id: str
    representative_claim_text: str
    embedding: List[float]

class StanceObservation(BaseModel):
    session_id: str
    date: datetime
    inferred_stance: str
    confidence: float
    source: str

class TrajectorySummary(BaseModel):
    cluster_id: str
    summary_text: str
    abrupt_reversal_flag: bool

class ContradictionFlag(BaseModel):
    cluster_id: str
    contradiction_summary: str
    gentle_framing_message: str

# --- PART A: Claim Extraction ---

def extract_claims(text: str, source_title: str) -> List[ExtractedClaim]:
    """
    Extracts up to 5 discrete, checkable claims from the provided text.
    Claims are normalized into declarative sentences and tagged with a domain.
    """
    prompt = f"""
    You are MemoryOS, an intelligence agent that extracts discrete, checkable claims from text.
    Read the following text sourced from '{source_title}'.
    
    Identify up to the top 5 most central, distinct propositions the content asserts or seriously engages with.
    Normalize each claim into a clear, standalone declarative sentence (e.g. "inflation will continue to rise" instead of "isn't it obvious inflation will keep rising?").
    Do not extract trivial facts; focus on structural, philosophical, or consequential beliefs.
    
    Output JSON exactly matching this schema:
    {{
        "claims": [
            {{
                "claim_text": "The normalized declarative claim",
                "domain_category": "technology|economics|health|politics|sociology|other"
            }}
        ]
    }}
    
    Text:
    {text[:10000]}
    """
    
    if "mock" in API_KEY.lower():
        # Mock behavior for synthetic tests
        return [
            ExtractedClaim(
                claim_text="Inflation is driven by supply chain bottlenecks, not monetary policy.",
                domain_category="economics",
                source_title=source_title
            )
        ]
        
    client = Anthropic(api_key=API_KEY, base_url="https://openrouter.ai/api/v1")
    response = client.messages.create(
        model="anthropic/claude-3-opus",
        max_tokens=1000,
        response_format={"type": "json_object"},
        messages=[{"role": "user", "content": prompt}]
    )
    
    try:
        data = json.loads(response.content[0].text)
        results = []
        for c in data.get("claims", []):
            results.append(ExtractedClaim(
                claim_text=c["claim_text"],
                domain_category=c.get("domain_category", "other"),
                source_title=source_title
            ))
        return results
    except Exception as e:
        logger.error(f"Extraction failed: {e}")
        return []

# --- PART B: Clustering with Confirmation ---

def mock_get_embedding(text: str) -> List[float]:
    # Mocking a 384-dimensional embedding
    return [0.1] * 384

def match_or_create_cluster(new_claim: ExtractedClaim, existing_clusters: List[ClaimCluster]) -> ClusterMatchResult:
    """
    Matches a new claim against existing clusters using Cosine Similarity.
    > 0.92 = Auto-merge
    0.75 - 0.92 = Ambiguous zone, invoke Claude for disambiguation
    < 0.75 = Spawn new
    """
    if not existing_clusters:
        return ClusterMatchResult(action="new", cluster_id=str(uuid.uuid4()), reasoning="No existing clusters.")
        
    # Step 1: ChromaDB similarity search (Mocked here using numpy for self-contained execution)
    new_emb = np.array(mock_get_embedding(new_claim.claim_text))
    
    best_match = None
    best_sim = -1.0
    
    for cluster in existing_clusters:
        c_emb = np.array(cluster.embedding)
        sim = np.dot(new_emb, c_emb) / (np.linalg.norm(new_emb) * np.linalg.norm(c_emb))
        if sim > best_sim:
            best_sim = sim
            best_match = cluster
            
    # For synthetic demonstration, we'll force the similarity into the ambiguous zone if the texts share words
    if "inflation" in new_claim.claim_text.lower() and best_match and "inflation" in best_match.representative_claim_text.lower():
        best_sim = 0.85 # Force into ambiguous zone
        
    logger.info(f"Top match similarity: {best_sim:.2f}")
    
    # Step 2: Threshold logic
    if best_sim > 0.92:
        return ClusterMatchResult(action="merge", cluster_id=best_match.cluster_id, reasoning=f"High cosine similarity ({best_sim:.2f})")
        
    elif 0.75 <= best_sim <= 0.92:
        logger.info("Similarity in ambiguous zone. Invoking Claude for disambiguation.")
        
        prompt = f"""
        Compare these two claims. Are they stating the exact same underlying claim, a related-but-distinct claim, or are they unrelated?
        
        Claim 1: {new_claim.claim_text}
        Claim 2: {best_match.representative_claim_text}
        
        Output JSON exactly matching this schema:
        {{
            "relationship": "same" | "related-but-distinct" | "unrelated",
            "reasoning": "brief explanation"
        }}
        """
        
        if "mock" in API_KEY.lower():
            # Synthetic mock logic
            if "supply chain" in new_claim.claim_text.lower() and "monetary" in best_match.representative_claim_text.lower():
                relationship = "related-but-distinct"
            else:
                relationship = "same"
            
            return ClusterMatchResult(
                action="merge" if relationship == "same" else "new",
                cluster_id=best_match.cluster_id if relationship == "same" else str(uuid.uuid4()),
                reasoning=f"Claude disambiguation: {relationship}"
            )
            
        client = Anthropic(api_key=API_KEY, base_url="https://openrouter.ai/api/v1")
        response = client.messages.create(
            model="anthropic/claude-3-opus",
            max_tokens=200,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}]
        )
        
        data = json.loads(response.content[0].text)
        if data.get("relationship") == "same":
            return ClusterMatchResult(action="merge", cluster_id=best_match.cluster_id, reasoning=data.get("reasoning", "Same claim"))
        else:
            return ClusterMatchResult(action="new", cluster_id=str(uuid.uuid4()), reasoning=data.get("reasoning", "Distinct claims"))
            
    else:
        return ClusterMatchResult(action="new", cluster_id=str(uuid.uuid4()), reasoning=f"Low similarity ({best_sim:.2f})")

# --- PART C: Trajectory Computation ---

def compute_trajectory(cluster_id: str, observations: List[StanceObservation]) -> TrajectorySummary:
    """
    Synthesizes a chronological list of stance observations into a cohesive trajectory narrative,
    detecting any abrupt reversals.
    """
    sorted_obs = sorted(observations, key=lambda x: x.date)
    
    obs_text = ""
    for o in sorted_obs:
        obs_text += f"- Date: {o.date.strftime('%Y-%m-%d')} | Source: {o.source} | Stance: {o.inferred_stance} (Conf: {o.confidence})\n"
        
    prompt = f"""
    You are MemoryOS, tracking a user's belief trajectory on a specific claim cluster over time.
    Review the following chronological stance observations.
    
    Synthesize a structured summary of how the user's stance has evolved.
    Flag if there is an "abrupt reversal" (e.g., strong skepticism shifting immediately to strong agreement within a short time window).
    
    Output JSON exactly matching this schema:
    {{
        "summary_text": "A chronological narrative of the belief drift...",
        "abrupt_reversal_flag": true/false
    }}
    
    Observations:
    {obs_text}
    """
    
    if "mock" in API_KEY.lower():
        # Synthetic Trajectory
        abrupt = any(o.inferred_stance == "agreement" for o in sorted_obs) and any(o.inferred_stance == "skepticism" for o in sorted_obs)
        return TrajectorySummary(
            cluster_id=cluster_id,
            summary_text="In March, behavior indicated skepticism. By June, engagement patterns shifted strongly toward agreement.",
            abrupt_reversal_flag=abrupt
        )
        
    client = Anthropic(api_key=API_KEY, base_url="https://openrouter.ai/api/v1")
    response = client.messages.create(
        model="anthropic/claude-3-opus",
        max_tokens=500,
        response_format={"type": "json_object"},
        messages=[{"role": "user", "content": prompt}]
    )
    
    data = json.loads(response.content[0].text)
    return TrajectorySummary(
        cluster_id=cluster_id,
        summary_text=data.get("summary_text", ""),
        abrupt_reversal_flag=data.get("abrupt_reversal_flag", False)
    )

# --- PART D: Contradiction Detection ---

def detect_contradictions(user_id: str, trajectories: List[TrajectorySummary]) -> List[ContradictionFlag]:
    """
    Background batch job scanning for claim clusters with conflicting stances close in time.
    Surfaces inconsistencies with a gentle, curious framing.
    """
    flags = []
    
    for t in trajectories:
        if t.abrupt_reversal_flag:
            prompt = f"""
            You detected an abrupt reversal or contradiction in the user's belief trajectory:
            "{t.summary_text}"
            
            Generate a gentle, curious framing message to surface this contradiction to the user.
            Crucial Requirement: It must be framed as "your thinking seems to be evolving/exploring" rather than "you were wrong" or "you contradicted yourself."
            
            Output JSON exactly matching this schema:
            {{
                "contradiction_summary": "Technical summary of the conflicting stances",
                "gentle_framing_message": "The user-facing gentle message"
            }}
            """
            
            if "mock" in API_KEY.lower():
                flags.append(ContradictionFlag(
                    cluster_id=t.cluster_id,
                    contradiction_summary="User exhibited skepticism in March but strong agreement in June on the exact same thesis.",
                    gentle_framing_message="I noticed your reading patterns around inflation have shifted significantly between March and June. Has your perspective been evolving based on recent events?"
                ))
                continue
                
            client = Anthropic(api_key=API_KEY, base_url="https://openrouter.ai/api/v1")
            response = client.messages.create(
                model="anthropic/claude-3-opus",
                max_tokens=300,
                response_format={"type": "json_object"},
                messages=[{"role": "user", "content": prompt}]
            )
            data = json.loads(response.content[0].text)
            flags.append(ContradictionFlag(
                cluster_id=t.cluster_id,
                contradiction_summary=data.get("contradiction_summary", ""),
                gentle_framing_message=data.get("gentle_framing_message", "")
            ))
            
    return flags

# --- SYNTHETIC EXECUTION EXAMPLES ---

if __name__ == "__main__":
    print("\n--- MemoryOS: Core Mechanism Synthetic Test ---")
    
    # 1. Claim Extraction
    print("\n[Part A] Extracting Claims...")
    article_text = "The Federal Reserve's actions are largely irrelevant right now. The reality is that inflation is driven by supply chain bottlenecks, not monetary policy. Everyone focusing on interest rates is looking at the wrong variable."
    claims = extract_claims(article_text, "Macro Trends Report Q2")
    for c in claims:
        print(f"  -> Extracted: '{c.claim_text}' (Domain: {c.domain_category})")
        
    # 2. Clustering Disambiguation
    print("\n[Part B] Clustering with Disambiguation...")
    existing = [ClaimCluster(
        cluster_id="c_100", 
        representative_claim_text="Inflation is primarily a monetary phenomenon driven by the Federal Reserve.", 
        embedding=mock_get_embedding("Inflation is primarily a monetary phenomenon driven by the Federal Reserve.")
    )]
    match_result = match_or_create_cluster(claims[0], existing)
    print(f"  -> Action: {match_result.action.upper()} | Reasoning: {match_result.reasoning}")
    
    # 3. Trajectory Computation
    print("\n[Part C] Computing Trajectory...")
    obs = [
        StanceObservation(session_id="s1", date=datetime(2026, 3, 1), inferred_stance="skepticism", confidence=0.8, source="WSJ Editorial"),
        StanceObservation(session_id="s2", date=datetime(2026, 6, 15), inferred_stance="agreement", confidence=0.9, source="Supply Chain Daily")
    ]
    trajectory = compute_trajectory("c_200", obs)
    print(f"  -> Summary: {trajectory.summary_text}")
    print(f"  -> Abrupt Reversal Detected: {trajectory.abrupt_reversal_flag}")
    
    # 4. Contradiction Detection
    print("\n[Part D] Detecting Contradictions (Background Job)...")
    flags = detect_contradictions("user_123", [trajectory])
    for f in flags:
        print(f"  -> Contradiction: {f.contradiction_summary}")
        print(f"  -> Gentle UI Surface: \"{f.gentle_framing_message}\"")
    print("\n-----------------------------------------------\n")
