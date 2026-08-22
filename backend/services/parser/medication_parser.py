import os, sys, re, json
from pathlib import Path
from typing import Dict, List, Optional, Any

try:
    from ..parser.base_parser import BaseParser
except ImportError:
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from services.parser.base_parser import BaseParser

DATA_DIR = Path(__file__).parent.parent.parent / 'data'

class MedicationParser(BaseParser):
    def __init__(self):
        super().__init__()
        self.med_map = {}
        try:
            med_file = DATA_DIR / 'medication_disease_map.json'
            if med_file.exists():
                with open(med_file, 'r', encoding='utf-8') as f:
                    self.med_map = json.load(f)
        except Exception:
            pass

    def parse(self, file_path: str, extracted_text: str = None) -> dict:
        if extracted_text is None:
            extracted_text = self.extract_text_from_file(file_path)
            
        text_lower = extracted_text.lower()
        disease_relevant_drugs = []
        other_medications = []
        clinical_observations = []
        
        freq_patterns = ["once daily", "twice daily", "od", "bd", "tds", "qid"]
        
        found_drugs = set()
        
        for drug_name, drug_info in self.med_map.items():
            if re.search(rf'\b{re.escape(drug_name)}\b', text_lower, re.IGNORECASE):
                dosage = None
                dosage_match = re.search(rf'{re.escape(drug_name)}\s*(\d+)\s*mg', text_lower, re.IGNORECASE)
                if dosage_match:
                    dosage = dosage_match.group(1) + " mg"
                    
                frequency = None
                for fp in freq_patterns:
                    if re.search(rf'{re.escape(drug_name)}.*?\b{fp}\b', text_lower, re.IGNORECASE):
                        frequency = fp
                        break
                        
                disease_relevant_drugs.append({
                    "drug": drug_name,
                    "dosage": dosage,
                    "frequency": frequency,
                    "implied_disease": drug_info.get("implied_disease"),
                    "orpha_code": drug_info.get("orpha_code"),
                    "implies_diagnosis": drug_info.get("implies_diagnosis", False)
                })
                
                clinical_observations.append(f"Patient on {drug_name} for {drug_info.get('implied_disease', 'unknown condition')}")
                found_drugs.add(drug_name.lower())
                
        other_matches = re.finditer(r'(?:tab|cap|inj|syp)\.?\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)?)\s+(\d+)\s*mg', text_lower)
        for m in other_matches:
            drug = m.group(1).strip()
            if drug.lower() not in found_drugs:
                other_medications.append({
                    "drug": drug,
                    "dosage": m.group(2) + " mg",
                    "frequency": None
                })
                found_drugs.add(drug.lower())
                
        findings = {
            "disease_relevant_drugs": disease_relevant_drugs,
            "other_medications": other_medications
        }
        
        doc_date = self.extract_date(extracted_text)
        confidence = 0.9 if disease_relevant_drugs else 0.7
        
        return self._build_result(
            document_type="medication_history",
            findings=findings,
            clinical_observations=clinical_observations,
            raw_text=extracted_text,
            confidence=confidence,
            warnings=[],
            document_date=doc_date
        )
