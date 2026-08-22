"""
Single report analysis endpoint (Approach 1: Quick Screen).
POST /api/analyze/single
"""

import os
import sys
import uuid
import hashlib
import tempfile
import traceback
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).parent.parent))

from services.document_classifier import classify_document
from services.parser.base_parser import BaseParser
from services.parser.blood_parser import BloodParser
from services.parser.urine_parser import UrineParser
from services.parser.radiology_parser import RadiologyParser
from services.parser.pathology_parser import PathologyParser
from services.parser.genetics_parser import GeneticsParser
from services.parser.clinical_notes_parser import ClinicalNotesParser
from services.parser.medication_parser import MedicationParser
from services.normalizer import normalize_markers, is_critical
from services.diagnosis import DiagnosisEngine
from services.nlp import NLPService
from services.explainer import DiagnosisExplainer
from utils.file_type_detector import detect_file_type

router = APIRouter()

# Parser registry
PARSERS = {
    "blood_report": BloodParser,
    "urine_report": UrineParser,
    "radiology_report": RadiologyParser,
    "pathology_report": PathologyParser,
    "genetic_report": GeneticsParser,
    "clinical_notes": ClinicalNotesParser,
    "medication_history": MedicationParser,
}


@router.post("/single")
async def analyze_single(
    file: UploadFile = File(...),
    age: Optional[int] = Form(None),
    sex: Optional[str] = Form(None),
    symptoms: Optional[str] = Form(None),
):
    """
    Approach 1: Quick Screen.
    Upload a single medical report for immediate rare disease pattern detection.
    """
    # Validate file size (5MB limit)
    max_size = int(os.getenv("MAX_FILE_SIZE_MB", "5")) * 1024 * 1024
    content = await file.read()
    if len(content) > max_size:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {max_size // (1024*1024)}MB.",
        )

    # Save to temp file
    temp_dir = tempfile.mkdtemp(prefix="raredx_")
    file_id = str(uuid.uuid4())[:8]
    safe_filename = f"{file_id}_{file.filename}"
    temp_path = os.path.join(temp_dir, safe_filename)

    try:
        with open(temp_path, "wb") as f:
            f.write(content)

        # Detect file type
        file_type = detect_file_type(temp_path)
        if file_type == "unknown":
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type. Please upload a PDF or image file.",
            )

        # Extract text
        base_parser = BaseParser()
        extracted_text = base_parser.extract_text_from_file(temp_path)

        if not extracted_text or len(extracted_text.strip()) < 20:
            raise HTTPException(
                status_code=422,
                detail="Could not extract text from file. Please ensure the document is readable.",
            )

        # Classify document
        classification = classify_document(temp_path, file.filename, extracted_text[:500])
        doc_type = classification["document_type"]

        # Parse with appropriate parser
        parser_class = PARSERS.get(doc_type, BloodParser)
        parser = parser_class()
        parsed = parser.parse(temp_path, extracted_text=extracted_text)

        # Normalize markers
        findings = parsed.get("findings", {})
        normalized = {}
        if doc_type in ("blood_report", "urine_report"):
            normalized = normalize_markers(findings)
        elif doc_type == "blood_report":
            normalized = normalize_markers(findings)

        # Check for critical values
        critical_values = []
        for marker, data in normalized.items():
            if isinstance(data, dict) and data.get("status", "").startswith("CRITICAL"):
                critical_values.append({
                    "marker": marker,
                    "value": data.get("value"),
                    "status": data.get("status"),
                    "unit": data.get("canonical_unit", ""),
                })

        # Parse symptoms
        symptom_list = []
        if symptoms:
            symptom_list = [s.strip() for s in symptoms.split(",") if s.strip()]

        # Run diagnosis
        engine = DiagnosisEngine()
        nlp = NLPService()

        # For genetic reports, build a mini patient profile
        if doc_type == "genetic_report":
            patient_profile = {
                "blood_markers": {},
                "urine_markers": {},
                "radiology_findings": [],
                "pathology_findings": [],
                "genetic_findings": findings.get("variants", []),
                "clinical_observations": parsed.get("clinical_observations", []),
                "hpo_terms": [],
                "medication_evidence": [],
            }
            results = engine.diagnose_comprehensive(patient_profile)
        elif doc_type == "pathology_report":
            patient_profile = {
                "blood_markers": {},
                "urine_markers": {},
                "radiology_findings": [],
                "pathology_findings": _build_pathology_findings(findings),
                "genetic_findings": [],
                "clinical_observations": parsed.get("clinical_observations", []),
                "hpo_terms": [],
                "medication_evidence": [],
            }
            results = engine.diagnose_comprehensive(patient_profile)
        else:
            results = engine.diagnose_single(
                normalized_markers=normalized,
                symptoms=symptom_list,
                age=age,
                sex=sex,
            )

        # Generate explanations
        explainer = DiagnosisExplainer()
        explained_results = []
        for r in results[:5]:  # Top 5 results
            explanation = explainer.explain(
                disease_name=r["disease"],
                score=r["score"],
                evidence=r.get("evidence", {}),
            )
            explained_results.append({**r, "explanation": explanation})

        # Extract HPO terms from symptoms
        hpo_matches = []
        if symptom_list:
            for symptom in symptom_list:
                terms = nlp.extract_hpo_terms(symptom)
                hpo_matches.extend(terms)

        return {
            "status": "success",
            "approach": "quick_screen",
            "document_classification": classification,
            "parsed_findings": findings,
            "normalized_markers": normalized,
            "critical_values": critical_values,
            "hpo_terms_matched": hpo_matches,
            "diagnosis_results": explained_results,
            "patient_info": {
                "age": age,
                "sex": sex,
                "symptoms_provided": symptom_list,
            },
            "warnings": parsed.get("warnings", []),
        }

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
    finally:
        # Cleanup temp files
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
            if os.path.exists(temp_dir):
                os.rmdir(temp_dir)
        except Exception:
            pass


def _build_pathology_findings(findings: dict) -> list:
    """Convert pathology parser findings to the format expected by diagnosis engine."""
    pathology_findings = []

    # Quantitative findings
    if "liver_copper" in findings:
        pathology_findings.append({
            "finding": "liver_copper_elevated" if findings["liver_copper"] > 50 else "liver_copper_normal",
            "value": findings["liver_copper"],
            "unit": "mcg/g dry weight",
        })

    if "liver_iron" in findings:
        pathology_findings.append({
            "finding": "liver_iron_elevated",
            "value": findings["liver_iron"],
            "unit": "mcg/g",
        })

    # Boolean findings
    boolean_findings = [
        "mallory_bodies", "steatohepatitis", "pas_positive_macrophages",
        "foamy_macrophages", "ring_granulomas", "hemosiderin_deposits",
        "copper_associated_protein", "hepatocyte_ballooning", "necrosis",
    ]
    for bf in boolean_findings:
        if findings.get(bf):
            pathology_findings.append({"finding": bf, "value": True})

    return pathology_findings
