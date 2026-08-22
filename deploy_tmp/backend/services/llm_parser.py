"""
Odyssey LLM-Powered Document Parser
Uses Google Gemini API to intelligently extract medical findings from documents.
Falls back to regex-based parsing if API key is not set.
"""
import os
import json
import httpx

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"

EXTRACTION_PROMPT = """You are a medical document analysis AI. Extract ALL medical findings from this document.

Return a JSON object with these fields (include only what you find):

{
  "document_type": "blood_report|radiology_report|genetic_report|pathology_report|clinical_notes|medication_history|urine_report",
  "patient_info": {
    "age": null,
    "sex": null,
    "date": null
  },
  "blood_markers": {
    "marker_name_lowercase": {"value": 123.4, "unit": "mg/dL", "status": "HIGH|LOW|NORMAL"}
  },
  "findings": [
    "Free text finding 1",
    "Free text finding 2"
  ],
  "diagnoses_mentioned": ["Any diagnoses explicitly mentioned"],
  "medications": ["Drug names mentioned"],
  "genetic_variants": [
    {"gene": "GENE_NAME", "variant": "c.xxx", "zygosity": "heterozygous|homozygous", "classification": "pathogenic|likely_pathogenic|vus|benign"}
  ],
  "symptoms": ["Symptom 1", "Symptom 2"],
  "critical_values": ["Any critically abnormal values noted"]
}

Rules:
- Use lowercase_with_underscores for marker names (e.g., "hemoglobin", "bilirubin_total", "alt", "ast")
- Include numeric values only, not ranges
- Mark status as HIGH, LOW, or NORMAL based on reference ranges
- If a value has no clear unit, still include the numeric value
- Extract ALL markers, not just abnormal ones
- Be thorough - missing a finding could delay a rare disease diagnosis

DOCUMENT TEXT:
"""

async def extract_with_gemini(text: str) -> dict:
    """
    Send document text to Gemini API for intelligent extraction.
    Returns structured medical findings.
    """
    if not GEMINI_API_KEY:
        return None
    
    payload = {
        "contents": [{
            "parts": [{
                "text": EXTRACTION_PROMPT + text
            }]
        }],
        "generationConfig": {
            "temperature": 0.1,
            "topP": 0.95,
            "maxOutputTokens": 4096,
            "responseMimeType": "application/json"
        }
    }
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{GEMINI_URL}?key={GEMINI_API_KEY}",
                json=payload,
                headers={"Content-Type": "application/json"}
            )
        
        if response.status_code == 200:
            result = response.json()
            # Extract text from Gemini response
            text_content = result["candidates"][0]["content"]["parts"][0]["text"]
            
            # Clean up JSON (remove markdown fences if present)
            text_content = text_content.strip()
            if text_content.startswith("```json"):
                text_content = text_content[7:]
            if text_content.startswith("```"):
                text_content = text_content[3:]
            if text_content.endswith("```"):
                text_content = text_content[:-3]
            
            parsed = json.loads(text_content.strip())
            return parsed
        else:
            print(f"[LLM] Gemini API error {response.status_code}: {response.text[:200]}")
            return None
            
    except Exception as e:
        print(f"[LLM] Gemini extraction failed: {str(e)}")
        return None


def merge_llm_with_parser(llm_result: dict, parser_result: dict) -> dict:
    """
    Merge LLM-extracted findings with regex-parser findings.
    LLM fills gaps that regex missed; regex provides structure.
    """
    if not llm_result:
        return parser_result
    
    merged = dict(parser_result)
    
    # Merge blood markers (LLM may find markers regex missed)
    llm_markers = llm_result.get("blood_markers", {})
    if llm_markers and isinstance(llm_markers, dict):
        existing = merged.get("markers", {})
        if isinstance(existing, dict):
            for marker, info in llm_markers.items():
                marker_lower = marker.lower().replace(" ", "_")
                if marker_lower not in existing:
                    if isinstance(info, dict):
                        existing[marker_lower] = info.get("value", info)
                    else:
                        existing[marker_lower] = info
            merged["markers"] = existing
    
    # Add findings the parser may have missed
    llm_findings = llm_result.get("findings", [])
    if llm_findings:
        existing_findings = merged.get("findings", [])
        if isinstance(existing_findings, list):
            for f in llm_findings:
                if f not in existing_findings:
                    existing_findings.append(f)
            merged["findings"] = existing_findings
        else:
            merged["findings"] = llm_findings
    
    # Add symptoms
    llm_symptoms = llm_result.get("symptoms", [])
    if llm_symptoms:
        existing_symptoms = merged.get("symptoms", [])
        if isinstance(existing_symptoms, list):
            merged["symptoms"] = list(set(existing_symptoms + llm_symptoms))
        else:
            merged["symptoms"] = llm_symptoms
    
    # Add genetic variants from LLM
    llm_variants = llm_result.get("genetic_variants", [])
    if llm_variants:
        existing_variants = merged.get("variants", [])
        if isinstance(existing_variants, list):
            merged["variants"] = existing_variants + llm_variants
        else:
            merged["variants"] = llm_variants
    
    # Add critical values
    llm_critical = llm_result.get("critical_values", [])
    if llm_critical:
        merged["critical_values"] = merged.get("critical_values", []) + llm_critical
    
    # Add diagnoses mentioned in the document
    llm_diagnoses = llm_result.get("diagnoses_mentioned", [])
    if llm_diagnoses:
        merged["diagnoses_mentioned"] = llm_diagnoses
    
    # Mark that LLM was used
    merged["llm_enhanced"] = True
    
    return merged
