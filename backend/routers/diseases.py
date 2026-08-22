"""
Disease knowledge base endpoints.
GET /api/diseases - List all known diseases
GET /api/diseases/{orpha_code} - Get specific disease info
"""

import os
import sys
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

sys.path.insert(0, str(Path(__file__).parent.parent))

router = APIRouter()

DATA_DIR = Path(__file__).parent.parent / "data"


def _load_disease_kb() -> dict:
    """Load disease knowledge base."""
    kb_path = DATA_DIR / "disease_kb.json"
    with open(kb_path, "r") as f:
        return json.load(f)


def _load_genetic_variants() -> dict:
    """Load genetic variants database."""
    gv_path = DATA_DIR / "genetic_variants.json"
    with open(gv_path, "r") as f:
        return json.load(f)


@router.get("/")
async def list_diseases():
    """List all diseases in the knowledge base."""
    kb = _load_disease_kb()
    diseases = []
    for name, info in kb.items():
        diseases.append({
            "name": name,
            "orpha_code": info.get("orpha_code"),
            "description": info.get("description", ""),
            "marker_count": len(info.get("marker_patterns", {})),
            "hpo_term_count": len(info.get("hpo_terms", [])),
        })
    return {"diseases": diseases, "total": len(diseases)}


@router.get("/{orpha_code}")
async def get_disease(orpha_code: str):
    """Get detailed information about a specific disease by Orphanet code."""
    kb = _load_disease_kb()
    gv = _load_genetic_variants()

    # Find disease by orpha code
    for name, info in kb.items():
        if info.get("orpha_code") == orpha_code:
            # Find associated genes
            associated_genes = []
            for gene, gene_info in gv.items():
                if gene_info.get("orpha_code") == orpha_code:
                    associated_genes.append({
                        "gene": gene,
                        "inheritance": gene_info.get("inheritance"),
                        "common_variants": gene_info.get("common_variants", []),
                        "diagnostic_threshold": gene_info.get("diagnostic_threshold"),
                    })

            return {
                "name": name,
                "orpha_code": orpha_code,
                "description": info.get("description", ""),
                "marker_patterns": info.get("marker_patterns", {}),
                "hpo_terms": info.get("hpo_terms", []),
                "associated_genes": associated_genes,
            }

    raise HTTPException(status_code=404, detail=f"Disease with ORPHA code {orpha_code} not found.")
