"""
MemoryOS FastAPI Server.
Personal Knowledge Graph Layer for AgentOS.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os

app = FastAPI(title="MemoryOS API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from .api.ingest import router as ingest_router
from .api.context import router as context_router
from .api.dashboard import router as dashboard_router

app.include_router(ingest_router)
app.include_router(context_router)
app.include_router(dashboard_router)
