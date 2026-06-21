"""
MemoryOS Stance Inference.
Maps passive behavioral signals to probabilistic stances without explicit notes.
Pure function design for strict testability.
"""
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

# ==========================================
# THRESHOLDS & WEIGHTS
# ==========================================

# MIN_CONFIDENCE_TO_STORE: 0.40
# Justification: Below 0.40, the signal is primarily noise (e.g. quick visits, accidental scrolling). 
# Storing these creates "trajectory bloat" where the graph falsely appears to fluctuate based on passing 
# exposure rather than actual intellectual engagement. We discard anything below 0.40 to keep the graph high-signal.
MIN_CONFIDENCE_TO_STORE = 0.40

# Base Confidence Weights
WEIGHT_DWELL_SCROLL = 0.30     # Dwell/Scroll indicate attention but not explicitly agreement
WEIGHT_HIGHLIGHT = 0.35        # Actively selecting text is a very strong engagement signal
WEIGHT_LEXICAL_BOOST = 0.20    # Explicit context keywords surrounding the highlight
WEIGHT_COUNTER_SESSION = 0.45  # Actively seeking out counter-arguments within 48h is highest signal

# ==========================================
# DATA STRUCTURES
# ==========================================

class CapturedSession:
    def __init__(self, session_id: str, url: str, captured_at: datetime, dwell_time_seconds: int, scroll_depth_pct: float, highlights: List[Dict[str, str]], raw_text: str = ""):
        self.session_id = session_id
        self.url = url
        self.captured_at = captured_at
        self.dwell_time_seconds = dwell_time_seconds
        self.scroll_depth_pct = scroll_depth_pct
        self.highlights = highlights
        self.raw_text = raw_text

class ExtractedClaim:
    def __init__(self, claim_text: str):
        self.claim_text = claim_text

class StanceObservation:
    def __init__(self, session_id: str, inferred_stance: str, confidence: float, signal_basis: Dict[str, Any]):
        self.session_id = session_id
        self.inferred_stance = inferred_stance
        self.confidence = confidence
        self.signal_basis = signal_basis

# ==========================================
# INFERENCE LOGIC
# ==========================================

def evaluate_lexical_boost(surrounding_context: str) -> float:
    """
    Checks for explicit agreement/disagreement language near highlights.
    Returns a confidence boost (0.0 to WEIGHT_LEXICAL_BOOST).
    """
    context_lower = surrounding_context.lower()
    
    agreement_keywords = ["exactly", "spot on", "this is true", "brilliant", "correct"]
    disagreement_keywords = ["wrong", "false", "this is wrong", "i don't buy this", "incorrect", "flawed"]
    
    if any(k in context_lower for k in agreement_keywords + disagreement_keywords):
        return WEIGHT_LEXICAL_BOOST
    return 0.0

def detect_counter_argument_session(primary_session: CapturedSession, related_sessions_in_window: List[CapturedSession]) -> bool:
    """
    Detects if a subsequent session within 48 hours indicates active skepticism.
    For this pure function, we assume the provided related_sessions_in_window have already 
    been pre-filtered by the caller to belong to the same cluster and represent a "counter-argument" embedding pattern.
    We just check the 48-hour temporal constraint.
    """
    for related in related_sessions_in_window:
        time_diff = related.captured_at - primary_session.captured_at
        if timedelta(seconds=0) < time_diff <= timedelta(hours=48):
            return True
    return False

def check_highlight_adjacency(highlights: List[Dict[str, str]], claim_text: str) -> bool:
    """
    Checks if any highlight is textually adjacent/related to the claim.
    MVP heuristic: word overlap.
    """
    claim_words = set(claim_text.lower().split())
    for h in highlights:
        h_words = set(h["text"].lower().split())
        # If there's more than 20% word overlap, consider it claim-adjacent
        if len(claim_words.intersection(h_words)) / max(1, len(claim_words)) > 0.2:
            return True
    return False

def infer_stance(session: CapturedSession, claim: ExtractedClaim, related_sessions_in_window: List[CapturedSession] = None) -> Optional[StanceObservation]:
    """
    Pure function implementing the complete behavioral-signal-to-stance heuristic table.
    Returns None if confidence is below MIN_CONFIDENCE_TO_STORE.
    """
    if related_sessions_in_window is None:
        related_sessions_in_window = []
        
    dwell = session.dwell_time_seconds
    scroll = session.scroll_depth_pct
    highlights = session.highlights
    
    confidence = 0.0
    stance = "low_engagement_exposure"
    basis = {"dwell": dwell, "scroll": scroll, "highlights_count": len(highlights)}
    
    has_adjacent_highlight = check_highlight_adjacency(highlights, claim.claim_text)
    
    # 3. Quick visit, low dwell
    if dwell < 30:
        confidence = 0.1 # Well below threshold
        stance = "low_engagement_exposure"
        
    # 2. High dwell + low scroll (Concentrated re-reading)
    elif dwell >= 120 and scroll < 0.4:
        stance = "scrutiny"
        confidence = WEIGHT_DWELL_SCROLL + 0.15 # 0.45 confidence
        basis["heuristic"] = "high_dwell_low_scroll"
        
    # 1. High dwell + high scroll
    elif dwell >= 60 and scroll >= 0.7:
        if has_adjacent_highlight:
            stance = "engaged_agreement"
            confidence = WEIGHT_DWELL_SCROLL + WEIGHT_HIGHLIGHT # 0.65 confidence
            basis["heuristic"] = "high_dwell_high_scroll_with_highlight"
        else:
            stance = "engaged_neutral"
            confidence = WEIGHT_DWELL_SCROLL # 0.30 - might not pass threshold without lexical boost
            basis["heuristic"] = "high_dwell_high_scroll_no_highlight"

    # 5. Lexical Boost (can push neutral sessions over the threshold, or reinforce agreement/scrutiny)
    if has_adjacent_highlight:
        # Find context
        for h in highlights:
            boost = evaluate_lexical_boost(h.get("surrounding_context", ""))
            if boost > 0:
                confidence += boost
                basis["lexical_boost_applied"] = True
                break

    # 4. Highlight + Counter-Argument Session within 48h
    if has_adjacent_highlight and detect_counter_argument_session(session, related_sessions_in_window):
        # This explicitly overrides "engaged_agreement" into active_skepticism because the user 
        # specifically left to go find counter-evidence.
        stance = "active_skepticism"
        confidence = WEIGHT_HIGHLIGHT + WEIGHT_COUNTER_SESSION # 0.80 confidence
        basis["heuristic"] = "highlight_followed_by_counter_search"

    # Normalize confidence to max 1.0
    confidence = min(1.0, confidence)
    
    # Noise Filtering Threshold
    if confidence < MIN_CONFIDENCE_TO_STORE:
        return None
        
    return StanceObservation(
        session_id=session.session_id,
        inferred_stance=stance,
        confidence=round(confidence, 2),
        signal_basis=basis
    )
