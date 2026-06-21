"""
MemoryOS Database Models.
Implements the Relational Belief Trajectory Graph using PostgreSQL.
"""
from sqlalchemy import Column, String, Float, DateTime, ForeignKey, Text, JSON, Integer
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime
import uuid

Base = declarative_base()

class CapturedSession(Base):
    __tablename__ = 'captured_sessions'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, index=True) # Multitenancy scaffold, though mostly single-user
    url = Column(Text, nullable=False)
    title = Column(Text)
    captured_at = Column(DateTime, default=datetime.utcnow)
    dwell_time_seconds = Column(Integer, default=0)
    scroll_depth_pct = Column(Float, default=0.0)
    raw_text_snapshot_minio_ref = Column(String) # Pointer to object storage for raw DOM
    
    extracted_claims = relationship("ExtractedClaim", back_populates="session")
    stance_observations = relationship("StanceObservation", back_populates="session")

class ClaimCluster(Base):
    __tablename__ = 'claim_clusters'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, index=True)
    representative_claim_text = Column(Text, nullable=False)
    first_seen_at = Column(DateTime, default=datetime.utcnow)
    last_seen_at = Column(DateTime, default=datetime.utcnow)
    
    claims = relationship("ExtractedClaim", back_populates="cluster")
    trajectory = relationship("Trajectory", back_populates="cluster", uselist=False)

class ExtractedClaim(Base):
    __tablename__ = 'extracted_claims'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    claim_text = Column(Text, nullable=False)
    claim_embedding_chroma_ref = Column(String) # ID mapping to ChromaDB memoryos_claims
    source_session_id = Column(String, ForeignKey('captured_sessions.id'))
    extracted_at = Column(DateTime, default=datetime.utcnow)
    canonical_claim_cluster_id = Column(String, ForeignKey('claim_clusters.id'))
    
    session = relationship("CapturedSession", back_populates="extracted_claims")
    cluster = relationship("ClaimCluster", back_populates="claims")

class StanceObservation(Base):
    __tablename__ = 'stance_observations'
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    claim_cluster_id = Column(String, ForeignKey('claim_clusters.id'))
    session_id = Column(String, ForeignKey('captured_sessions.id'))
    
    # enum: agreement, skepticism, curiosity, dismissal, neutral-exposure
    inferred_stance = Column(String(50)) 
    confidence = Column(Float)
    
    # Stores the heuristics that drove this: {"dwell": 120, "scroll": 0.8, "highlights": ["text..."]}
    signal_basis = Column(JSON) 
    
    session = relationship("CapturedSession", back_populates="stance_observations")

class Trajectory(Base):
    """
    Chronological summary of belief drift across a specific claim cluster.
    """
    __tablename__ = 'trajectories'
    
    claim_cluster_id = Column(String, ForeignKey('claim_clusters.id'), primary_key=True)
    computed_drift_summary = Column(Text)
    last_computed_at = Column(DateTime, default=datetime.utcnow)
    
    cluster = relationship("ClaimCluster", back_populates="trajectory")
