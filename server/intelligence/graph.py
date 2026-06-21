"""
MemoryOS Trajectory Threading Graph.
LangGraph implementation tracking beliefs from raw capture to chronological trajectory.
"""
from typing import TypedDict, List, Dict, Any
from langgraph.graph import StateGraph, END
from loguru import logger
from .llm_router import summarize_dom_groq, extract_claims_claude

class MemoryState(TypedDict):
    session_id: str
    raw_payload: Dict[str, Any]
    clean_text: str
    extracted_claims: List[str]
    inferred_stance: str
    threaded_clusters: List[str]

def extract_content_node(state: MemoryState) -> MemoryState:
    logger.info(f"Extracting clean text for session {state['session_id']}")
    # Use Groq to strip boilerplate
    state["clean_text"] = summarize_dom_groq(state["raw_payload"].get("raw_text", ""))
    return state

def extract_claims_node(state: MemoryState) -> MemoryState:
    logger.info(f"Extracting claims for session {state['session_id']}")
    # Use Claude to extract claims
    state["extracted_claims"] = extract_claims_claude(state["clean_text"])
    return state

def thread_trajectory_node(state: MemoryState) -> MemoryState:
    logger.info(f"Threading trajectory for session {state['session_id']}")
    from .clustering import thread_claim_into_cluster
    
    state["threaded_clusters"] = []
    for claim in state["extracted_claims"]:
        cluster_id = thread_claim_into_cluster(claim)
        state["threaded_clusters"].append(cluster_id)
        
    return state

def infer_stance_node(state: MemoryState) -> MemoryState:
    logger.info(f"Inferring stance for session {state['session_id']}")
    from .stance import infer_stance_from_behavior
    
    state["inferred_stance"] = infer_stance_from_behavior(state["raw_payload"])
    
    # At this point, we would save to the PostgreSQL database:
    # ExtractedClaim -> ClaimCluster
    # StanceObservation
    return state

def build_memory_graph() -> StateGraph:
    workflow = StateGraph(MemoryState)
    
    workflow.add_node("content_extraction", extract_content_node)
    workflow.add_node("claim_extraction", extract_claims_node)
    workflow.add_node("trajectory_threading", thread_trajectory_node)
    workflow.add_node("stance_inference", infer_stance_node)
    
    workflow.set_entry_point("content_extraction")
    workflow.add_edge("content_extraction", "claim_extraction")
    workflow.add_edge("claim_extraction", "trajectory_threading")
    workflow.add_edge("trajectory_threading", "stance_inference")
    workflow.add_edge("stance_inference", END)
    
    return workflow.compile()

def process_memory_capture(session_id: str, payload: dict):
    """Entrypoint for the Background Task."""
    initial_state = MemoryState(
        session_id=session_id,
        raw_payload=payload,
        clean_text="",
        extracted_claims=[],
        inferred_stance="",
        threaded_clusters=[]
    )
    graph = build_memory_graph()
    final_state = graph.invoke(initial_state)
    logger.info(f"Successfully processed capture {session_id}. Extracted {len(final_state['extracted_claims'])} claims.")
