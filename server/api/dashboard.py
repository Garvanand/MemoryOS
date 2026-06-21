"""
MemoryOS Dashboard API.
Serves the React frontend and local graph queries.
"""
from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["UI"])
templates = Jinja2Templates(directory="server/templates")

@router.get("/dashboard", response_class=HTMLResponse)
def get_dashboard(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})

@router.get("/api/v1/memoryos/query")
def query_trajectory(q: str):
    """
    Mock endpoint querying the Trajectory Graph.
    """
    if "inflation" in q.lower():
        return {
            "query": q,
            "trajectory_summary": "Your thinking evolved. In March, you read Krugman and exhibited strong agreement (high dwell, highlights) that inflation was transitory. By June, after extensively re-reading and scrutinizing Dalio's warnings (high dwell, low scroll), your stance shifted toward structural inflation. You are currently leaning toward structural, though with some skepticism.",
            "data_points": [
                {"date": "2026-03-12", "source": "NYT Opinion", "stance": "agreement"},
                {"date": "2026-06-04", "source": "Bridgewater Research", "stance": "skepticism_scrutiny"}
            ]
        }
    return {
        "query": q,
        "trajectory_summary": "Insufficient data to form a belief trajectory on this topic.",
        "data_points": []
    }
