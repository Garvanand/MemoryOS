import pytest
from datetime import datetime, timedelta
from server.intelligence.stance import infer_stance, CapturedSession, ExtractedClaim

@pytest.fixture
def base_claim():
    return ExtractedClaim(claim_text="Universal Basic Income will destroy labor participation rates.")

def test_engaged_agreement(base_claim):
    # High dwell (150s), High scroll (90%), Adjacant highlight
    session = CapturedSession(
        session_id="s1",
        url="http://test.com/ubi",
        captured_at=datetime.now(),
        dwell_time_seconds=150,
        scroll_depth_pct=0.9,
        highlights=[{"text": "destroy labor participation", "surrounding_context": "The evidence shows UBI will destroy labor participation."}]
    )
    obs = infer_stance(session, base_claim, [])
    assert obs is not None
    assert obs.inferred_stance == "engaged_agreement"
    # Dwell/Scroll (0.3) + Highlight (0.35) = 0.65
    assert obs.confidence >= 0.65 

def test_scrutiny(base_claim):
    # High dwell (200s), Low scroll (20%) -> staring at a section
    session = CapturedSession(
        session_id="s2",
        url="http://test.com/ubi",
        captured_at=datetime.now(),
        dwell_time_seconds=200,
        scroll_depth_pct=0.2,
        highlights=[]
    )
    obs = infer_stance(session, base_claim, [])
    assert obs is not None
    assert obs.inferred_stance == "scrutiny"
    # Dwell/Scroll weight + 0.15 = 0.45
    assert obs.confidence >= 0.45

def test_low_engagement_discarded(base_claim):
    # Quick bounce (10s)
    session = CapturedSession(
        session_id="s3",
        url="http://test.com/ubi",
        captured_at=datetime.now(),
        dwell_time_seconds=10,
        scroll_depth_pct=0.1,
        highlights=[]
    )
    obs = infer_stance(session, base_claim, [])
    assert obs is None # Should be discarded below MIN_CONFIDENCE_TO_STORE (0.4)

def test_active_skepticism(base_claim):
    # Dwell/Scroll + Highlight
    session1_time = datetime.now()
    session1 = CapturedSession(
        session_id="s4",
        url="http://test.com/ubi",
        captured_at=session1_time,
        dwell_time_seconds=100,
        scroll_depth_pct=0.8,
        highlights=[{"text": "destroy labor participation", "surrounding_context": "UBI will destroy labor participation."}]
    )
    
    # Related counter-argument session 10 hours later
    counter_session = CapturedSession(
        session_id="s5",
        url="http://test.com/ubi-debunked",
        captured_at=session1_time + timedelta(hours=10),
        dwell_time_seconds=300,
        scroll_depth_pct=1.0,
        highlights=[]
    )
    
    obs = infer_stance(session1, base_claim, [counter_session])
    assert obs is not None
    assert obs.inferred_stance == "active_skepticism"
    # Highlight (0.35) + Counter (0.45) = 0.80
    assert obs.confidence >= 0.80

def test_lexical_boost(base_claim):
    # High dwell, High scroll, but explicit text context "exactly"
    session = CapturedSession(
        session_id="s6",
        url="http://test.com/ubi",
        captured_at=datetime.now(),
        dwell_time_seconds=150,
        scroll_depth_pct=0.9,
        highlights=[{"text": "destroy labor participation", "surrounding_context": "Exactly! The evidence shows UBI will destroy labor participation."}]
    )
    obs = infer_stance(session, base_claim, [])
    assert obs is not None
    assert obs.inferred_stance == "engaged_agreement"
    # Normal (0.65) + Boost (0.2) = 0.85
    assert obs.confidence >= 0.85
