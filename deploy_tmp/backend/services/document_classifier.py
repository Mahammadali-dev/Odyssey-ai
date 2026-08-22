import re
from typing import Dict, Any, Optional

# Mock for utils.date_extractor, assuming it exists or can be replaced later
try:
    from backend.utils.date_extractor import extract_date
except ImportError:
    def extract_date(text: str) -> Optional[str]:
        # Basic regex to find dates like YYYY-MM-DD or DD/MM/YYYY
        match = re.search(r'\b(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})\b', text)
        return match.group(1) if match else None

def classify_document(file_path: str, filename: str, extracted_text: str) -> Dict[str, Any]:
    text = extracted_text.lower()
    
    categories = [
        {
            "type": "genetic_report",
            "keywords": ["variant", "pathogenic", "vus", "exome", "sequencing", "allele", "heterozygous", "homozygous", "acmg", "gene panel", "chromosome", "base pair", "deletion", "duplication", "missense", "nonsense"],
            "threshold": 3
        },
        {
            "type": "pathology_report",
            "keywords": ["biopsy", "histopathology", "microscopy", "specimen", "staining", "h&e", "pas", "iron stain", "copper stain", "periodic acid", "fibrosis", "cirrhosis", "inflammation", "necrosis", "quantification mcg/g"],
            "threshold": 3
        },
        {
            "type": "radiology_report",
            "keywords": ["mri", "ct scan", "ultrasound", "x-ray", "radiograph", "impression", "findings", "cm measures", "echo", "hepatomegaly", "splenomegaly", "hyperintense", "hypointense", "signal", "mm in diameter"],
            "threshold": 3
        },
        {
            "type": "urine_report",
            "keywords": ["urine", "24-hour", "creatinine clearance", "urine copper", "organic acid", "amino acid urine", "urinalysis", "microscopy", "casts", "specific gravity"],
            "threshold": 2
        },
        {
            "type": "clinical_notes",
            "keywords": ["history of", "chief complaint", "examination", "diagnosis", "impression", "plan", "referral", "discharge summary", "follow up", "prescribed", "advised"],
            "threshold": 3
        },
        {
            "type": "medication_history",
            "keywords": ["tablet", "capsule", "mg", "twice daily", "od", "bd", "tds", "prescription", "medication list", "current medications", "drug history"],
            "threshold": 3
        }
    ]
    
    for category in categories:
        matched_keywords = sum(1 for kw in category["keywords"] if kw in text)
        if matched_keywords >= category["threshold"]:
            confidence = min(1.0, matched_keywords / (category["threshold"] + 2))
            return {
                "document_type": category["type"],
                "confidence": confidence,
                "detected_date": extract_date(extracted_text)
            }
            
    # Default fallback
    has_numeric = bool(re.search(r'\d+\.?\d*', text))
    has_lab_markers = any(marker in text for marker in ["hemoglobin", "glucose", "wbc", "rbc", "platelet", "creatinine"])
    
    if has_numeric and has_lab_markers:
        return {
            "document_type": "blood_report",
            "confidence": 0.5,
            "detected_date": extract_date(extracted_text)
        }
        
    return {
        "document_type": "blood_report",
        "confidence": 0.1,
        "detected_date": extract_date(extracted_text)
    }
