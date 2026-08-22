"""
Odyssey - Smart Triage Assistant for Rare Diseases
FastAPI Application

Provides two diagnostic approaches:
1. Quick Screen: Single blood report upload
2. Comprehensive Case File: Multi-document upload with cross-correlation
3. WhatsApp Integration: Send medical documents via WhatsApp
"""

import os
import sys
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Ensure backend is on path
sys.path.insert(0, str(Path(__file__).parent))

from routers import analyze, case_file, diseases, whatsapp


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown."""
    print("[INFO] Odyssey - Smart Triage Assistant starting up...")
    print("[INFO] Loading disease knowledge base (510 diseases, 337 genes)...")
    print("[INFO] System ready.")
    yield
    print("[INFO] Shutting down...")


app = FastAPI(
    title="Odyssey",
    description=(
        "Odyssey - Smart Triage Assistant for Rare Diseases. "
        "AI-powered rare disease pattern detection from medical documents. "
        "Supports single blood report quick-screen, comprehensive "
        "multi-document case file analysis, and WhatsApp integration."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

from fastapi.staticfiles import StaticFiles

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(analyze.router, prefix="/api/analyze", tags=["Analysis"])
app.include_router(case_file.router, prefix="/api/analyze", tags=["Case File"])
app.include_router(diseases.router, prefix="/api/diseases", tags=["Diseases"])
app.include_router(whatsapp.router, tags=["WhatsApp"])

# Mount static frontend
frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")


@app.get("/api")
async def root():
    return {
        "name": "Odyssey",
        "tagline": "Smart Triage Assistant for Rare Diseases",
        "version": "1.0.0",
        "diseases_covered": 510,
        "genes_mapped": 337,
        "endpoints": {
            "single_report": "POST /api/analyze/single",
            "case_file": "POST /api/analyze/case-file",
            "diseases": "GET /api/diseases",
            "whatsapp": "POST /api/whatsapp",
        },
        "status": "running",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
