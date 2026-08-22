import os, sys, re, json
from pathlib import Path
from typing import Dict, List, Optional, Any

try:
    from ..parser.base_parser import BaseParser
except ImportError:
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from services.parser.base_parser import BaseParser

DATA_DIR = Path(__file__).parent.parent.parent / 'data'

class ClinicalNotesParser(BaseParser):
    def parse(self, file_path: str, extracted_text: str = None) -> dict:
        if extracted_text is None:
            extracted_text = self.extract_text_from_file(file_path)
            
        text_lower = extracted_text.lower()
        findings = {}
        
        clinical_signs_map = {
            "HP:0002613": ["kayser-fleischer", "kf ring"],
            "HP:0040141": ["asterixis", "liver flap"],
            "HP:0001337": ["tremor"],
            "HP:0001260": ["dysarthria", "slurred speech"],
            "HP:0001744": ["splenomegaly", "spleen palpable"],
            "HP:0002240": ["hepatomegaly", "liver palpable"],
            "HP:0000952": ["jaundice", "icterus", "icteric"],
            "HP:0009830": ["peripheral neuropathy", "neuropathy"],
            "HP:0001251": ["ataxia", "unsteady gait"],
            "HP:0001332": ["dystonia"],
            "HP:0001257": ["spasticity", "spastic"],
            "HP:0001250": ["seizure", "convulsion", "epilepsy"],
            "HP:0001268": ["cognitive decline", "dementia"],
            "HP:0000708": ["psychiatric", "depression", "psychosis", "behavioral"],
            "HP:0001903": ["anemia"],
            "HP:0001873": ["thrombocytopenia", "low platelet"],
            "HP:0001541": ["ascites"],
            "HP:0000969": ["edema", "oedema", "swelling"],
            "HP:0001254": ["fatigue", "weakness", "lethargy"],
            "HP:0001824": ["weight loss"],
            "HP:0002027": ["abdominal pain"],
            "HP:0002653": ["bone pain"],
            "HP:0007957": ["corneal", "corneal opacity"],
            "HP:0010729": ["cherry red spot", "cherry-red spot"],
            "HP:0001014": ["angiokeratoma"],
            "HP:0001638": ["cardiomyopathy"],
            "HP:0003198": ["myopathy", "muscle weakness"],
            "HP:0002094": ["respiratory", "dyspnea", "shortness of breath"]
        }
        
        hpo_terms = {}
        clinical_observations = []
        for hpo, signs in clinical_signs_map.items():
            for sign in signs:
                if re.search(r'\b' + re.escape(sign) + r'\b', text_lower):
                    hpo_terms[hpo] = sign
                    clinical_observations.append(sign)
                    break
        
        findings["hpo_terms"] = hpo_terms
        
        prev_diag_patterns = [r"diagnosed with\s+([a-zA-Z\s]+)", r"diagnosis:\s*([a-zA-Z\s]+)", r"impression:\s*([a-zA-Z\s]+)", r"assessment:\s*([a-zA-Z\s]+)"]
        prev_diags = []
        for pat in prev_diag_patterns:
            matches = re.finditer(pat, text_lower)
            for m in matches:
                if m.group(1).strip():
                    prev_diags.append(m.group(1).strip()[:50])
        findings["previous_diagnoses"] = prev_diags
        
        symptoms_patterns = [r"complains of\s+([a-zA-Z\s]+)", r"presenting with\s+([a-zA-Z\s]+)", r"chief complaint\s+([a-zA-Z\s]+)", r"history of present illness\s+([a-zA-Z\s]+)"]
        symptoms = []
        for pat in symptoms_patterns:
            matches = re.finditer(pat, text_lower)
            for m in matches:
                if m.group(1).strip():
                    symptoms.append(m.group(1).strip()[:50])
        findings["symptoms"] = symptoms
        
        admission_patterns = [r"admitted for\s+([a-zA-Z\s]+)", r"admitted with\s+([a-zA-Z\s]+)", r"reason for admission\s+([a-zA-Z\s]+)"]
        admission_reason = None
        for pat in admission_patterns:
            m = re.search(pat, text_lower)
            if m and m.group(1).strip():
                admission_reason = m.group(1).strip()[:50]
                break
        findings["admission_reason"] = admission_reason
        
        treatment_response = []
        tr_patterns = ["improved with", "no improvement", "responded to", "failed to respond"]
        for p in tr_patterns:
            if p in text_lower:
                treatment_response.append(p)
        findings["treatment_response"] = treatment_response
        
        doc_date = self.extract_date(extracted_text)
        confidence = 0.85
        
        return self._build_result(
            document_type="clinical_notes",
            findings=findings,
            clinical_observations=list(set(clinical_observations)),
            raw_text=extracted_text,
            confidence=confidence,
            warnings=[],
            document_date=doc_date
        )
