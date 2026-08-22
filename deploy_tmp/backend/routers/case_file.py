"""
Multi-document case file analysis endpoint (Approach 2: Comprehensive).
POST /api/analyze/case-file
"""

import os
import sys
import uuid
import hashlib
import tempfile
import traceback
from pathlib import Path
from typing import Optional, List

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
from services.timeline_builder import TimelineBuilder
from services.cross_document_correlator import CrossDocumentCorrelator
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

# Max limits
MAX_FILES = int(os.getenv("MAX_FILES", "10"))
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "5"))
MAX_TOTAL_SIZE_MB = 50


@router.post("/case-file")
async def analyze_case_file(
    files: List[UploadFile] = File(...),
    age: Optional[int] = Form(None),
    sex: Optional[str] = Form(None),
    patient_history: Optional[str] = Form(None),
):
    """
    Approach 2: Comprehensive Patient Case File.
    Upload multiple medical documents for cross-correlated rare disease analysis.
    Supports up to 10 files, 5MB each.
    """
    # Validate file count
    if len(files) > MAX_FILES:
        raise HTTPException(
            status_code=413,
            detail=f"Too many files. Maximum is {MAX_FILES} files.",
        )

    if len(files) == 0:
        raise HTTPException(status_code=400, detail="No files uploaded.")

    # Read all files and validate sizes
    file_contents = []
    total_size = 0
    max_per_file = MAX_FILE_SIZE_MB * 1024 * 1024
    oversized = []

    for f in files:
        content = await f.read()
        total_size += len(content)
        if len(content) > max_per_file:
            oversized.append(f"{f.filename} ({len(content) // (1024*1024)}MB)")
        else:
            file_contents.append({"filename": f.filename, "content": content})

    if oversized:
        raise HTTPException(
            status_code=413,
            detail=f"Files too large (max {MAX_FILE_SIZE_MB}MB each): {', '.join(oversized)}",
        )

    if total_size > MAX_TOTAL_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"Total upload size exceeds {MAX_TOTAL_SIZE_MB}MB limit.",
        )

    # Save all files to temp directory
    temp_dir = tempfile.mkdtemp(prefix="raredx_case_")
    batch_id = str(uuid.uuid4())[:8]
    temp_paths = []

    try:
        for fc in file_contents:
            file_id = str(uuid.uuid4())[:8]
            safe_name = f"{batch_id}_{file_id}_{fc['filename']}"
            temp_path = os.path.join(temp_dir, safe_name)
            with open(temp_path, "wb") as f:
                f.write(fc["content"])
            temp_paths.append({
                "path": temp_path,
                "original_filename": fc["filename"],
            })

        # === PROCESSING PIPELINE ===

        # Step 1: Extract text and classify each document
        base_parser = BaseParser()
        text_hashes = set()
        document_results = []
        document_classifications = []
        warnings = []

        for tp in temp_paths:
            path = tp["path"]
            filename = tp["original_filename"]

            try:
                # Detect file type
                file_type = detect_file_type(path)
                if file_type == "unknown":
                    warnings.append(f"Skipped {filename}: unsupported file type.")
                    continue

                # Extract text
                extracted_text = base_parser.extract_text_from_file(path)
                if not extracted_text or len(extracted_text.strip()) < 10:
                    warnings.append(
                        f"Could not extract text from {filename}. Skipped."
                    )
                    continue

                # Duplicate detection
                text_hash = hashlib.md5(extracted_text.encode()).hexdigest()
                if text_hash in text_hashes:
                    warnings.append(
                        f"Duplicate document detected and skipped: {filename}"
                    )
                    continue
                text_hashes.add(text_hash)

                # Classify document
                classification = classify_document(path, filename, extracted_text[:500])
                doc_type = classification["document_type"]
                classification["filename"] = filename
                document_classifications.append(classification)

                # Parse with appropriate parser
                parser_class = PARSERS.get(doc_type, BloodParser)
                parser = parser_class()
                parsed = parser.parse(path, extracted_text=extracted_text)
                parsed["source_filename"] = filename
                parsed["classification"] = classification

                if parsed.get("warnings"):
                    warnings.extend(parsed["warnings"])

                document_results.append(parsed)

            except Exception as e:
                warnings.append(f"Error processing {filename}: {str(e)}")
                traceback.print_exc()

        if not document_results:
            raise HTTPException(
                status_code=422,
                detail="No documents could be processed. Please check file quality.",
            )

        # Step 2: Build timeline
        timeline_builder = TimelineBuilder()
        timeline_data = timeline_builder.build(document_results)

        # Create a normalizer adapter for the correlator
        class _NormalizerAdapter:
            def normalize_markers(self, findings):
                return normalize_markers(findings)

        normalizer_instance = _NormalizerAdapter()

        correlator = CrossDocumentCorrelator(normalizer=normalizer_instance)
        patient_profile = correlator.correlate(document_results, timeline_data)

        # Step 4: Normalize all blood and urine markers
        blood_normalized = normalize_markers(patient_profile.get("blood_markers", {}))
        urine_normalized = normalize_markers(patient_profile.get("urine_markers", {}))

        # Update patient profile with normalized data
        patient_profile["blood_markers"] = blood_normalized
        patient_profile["urine_markers"] = urine_normalized

        # Step 5: Check for critical values across all documents
        critical_values = []
        for marker, data in {**blood_normalized, **urine_normalized}.items():
            if isinstance(data, dict) and data.get("status", "").startswith("CRITICAL"):
                critical_values.append({
                    "marker": marker,
                    "value": data.get("value"),
                    "status": data.get("status"),
                    "unit": data.get("canonical_unit", ""),
                })

        # Step 6: Add trend analysis to patient profile
        patient_profile["longitudinal_trends"] = timeline_data.get(
            "longitudinal_trends", {}
        )
        patient_profile["trend_analysis"] = timeline_data.get("trend_analysis", {})

        # Step 7: Run enhanced diagnosis engine
        engine = DiagnosisEngine()
        diagnosis_results = engine.diagnose_comprehensive(patient_profile)

        # Step 8: Generate explanations
        explainer = DiagnosisExplainer()
        explained_results = []
        data_quality = patient_profile.get("data_quality", {})

        for r in diagnosis_results[:5]:  # Top 5 results
            explanation = explainer.explain(
                disease_name=r["disease"],
                score=r["score"],
                evidence=r.get("evidence", {}),
                data_quality=data_quality,
            )
            explained_results.append({**r, "explanation": explanation})

        # Step 9: Build document summary
        doc_type_counts = {}
        for dc in document_classifications:
            dt = dc["document_type"]
            doc_type_counts[dt] = doc_type_counts.get(dt, 0) + 1

        doc_summary = {
            "total_documents": len(document_results),
            "total_uploaded": len(file_contents),
            "duplicates_skipped": len(file_contents) - len(document_results) - len(
                [w for w in warnings if "Skipped" in w or "Error" in w]
            ),
            "document_types": [
                f"{dtype} x{count}" for dtype, count in doc_type_counts.items()
            ],
            "date_range": _get_date_range(document_results),
            "classifications": document_classifications,
        }

        # Step 10: Extract patient history HPO terms
        nlp = NLPService()
        history_hpo = []
        if patient_history:
            history_hpo = nlp.extract_hpo_terms(patient_history)

        # Build response
        return {
            "status": "success",
            "approach": "comprehensive_case_file",
            "document_summary": doc_summary,
            "critical_values": critical_values,
            "timeline": timeline_data.get("timeline", []),
            "longitudinal_trends": timeline_data.get("longitudinal_trends", {}),
            "trend_analysis": timeline_data.get("trend_analysis", {}),
            "genetic_findings": patient_profile.get("genetic_findings", []),
            "pathology_findings": patient_profile.get("pathology_findings", []),
            "radiology_findings": patient_profile.get("radiology_findings", []),
            "clinical_observations": patient_profile.get("clinical_observations", []),
            "medication_evidence": patient_profile.get("medication_evidence", []),
            "hpo_terms": patient_profile.get("hpo_terms", []),
            "diagnosis_results": explained_results,
            "data_quality": data_quality,
            "missing_tests_recommended": data_quality.get(
                "missing_high_value_tests", []
            ),
            "patient_info": {
                "age": age,
                "sex": sex,
                "history_provided": bool(patient_history),
                "history_hpo_terms": history_hpo,
            },
            "warnings": warnings,
        }

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Case file analysis failed: {str(e)}")
    finally:
        # Cleanup all temp files
        try:
            for tp in temp_paths:
                if os.path.exists(tp["path"]):
                    os.remove(tp["path"])
            # Remove any preprocessed images
            for f in os.listdir(temp_dir):
                fp = os.path.join(temp_dir, f)
                if os.path.isfile(fp):
                    os.remove(fp)
            os.rmdir(temp_dir)
        except Exception:
            pass


def _get_date_range(results: list) -> str:
    """Get the date range across all parsed documents."""
    dates = []
    for r in results:
        d = r.get("document_date")
        if d and d != "date_unknown":
            dates.append(d)

    if not dates:
        return "No dates extracted"

    dates.sort()
    if len(dates) == 1:
        return dates[0]
    return f"{dates[0]} to {dates[-1]}"
