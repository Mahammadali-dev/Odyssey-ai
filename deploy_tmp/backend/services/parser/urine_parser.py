import os, sys, re, json
from pathlib import Path
from typing import Dict, List, Optional, Any

try:
    from ..parser.base_parser import BaseParser
except ImportError:
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from services.parser.base_parser import BaseParser

DATA_DIR = Path(__file__).parent.parent.parent / 'data'

class UrineParser(BaseParser):
    def parse(self, file_path: str, extracted_text: str = None) -> dict:
        if extracted_text is None:
            extracted_text = self.extract_text_from_file(file_path)
            
        text_lower = extracted_text.lower()
        findings = {}
        
        patterns = {
            "urine_copper_24h": [r"urine copper\s*[:\-]?\s*(\d+\.?\d*)", r"24.*?h.*?copper\s*[:\-]?\s*(\d+\.?\d*)", r"cu.*?24.*?h\s*[:\-]?\s*(\d+\.?\d*)", r"urinary copper\s*[:\-]?\s*(\d+\.?\d*)"],
            "urine_copper_spot": [r"spot.*?copper\s*[:\-]?\s*(\d+\.?\d*)", r"copper.*?creatinine\s*[:\-]?\s*(\d+\.?\d*)"],
            "urine_protein_24h": [r"24.*?h.*?protein\s*[:\-]?\s*(\d+\.?\d*)", r"urine protein\s*[:\-]?\s*(\d+\.?\d*)"],
            "urine_creatinine": [r"urine creatinine\s*[:\-]?\s*(\d+\.?\d*)", r"urinary creatinine\s*[:\-]?\s*(\d+\.?\d*)"],
            "urine_calcium_24h": [r"24.*?h.*?calcium\s*[:\-]?\s*(\d+\.?\d*)", r"urine calcium\s*[:\-]?\s*(\d+\.?\d*)"],
            "urine_oxalate_24h": [r"24.*?h.*?oxalate\s*[:\-]?\s*(\d+\.?\d*)", r"urine oxalate\s*[:\-]?\s*(\d+\.?\d*)"],
            "pH": [r"ph\s*[:\-]?\s*(\d+\.?\d*)"],
            "specific_gravity": [r"specific gravity\s*[:\-]?\s*(\d+\.?\d*)", r"sp\.?\s*gr\s*[:\-]?\s*(\d+\.?\d*)"]
        }
        
        for marker, regex_list in patterns.items():
            for p in regex_list:
                match = re.search(p, text_lower)
                if match:
                    try:
                        findings[marker] = float(match.group(1))
                        break
                    except ValueError:
                        pass
        
        if re.search(r"organic acid|methylmalonic|propionic", text_lower):
            findings["urine_organic_acids"] = True
            
        if re.search(r"amino acid|aminoacid", text_lower):
            findings["urine_amino_acids"] = True
            
        glucose_match = re.search(r"glucose\s*[:\-]?\s*([a-zA-Z\+]+)", text_lower)
        if glucose_match:
            findings["glucose_urine"] = glucose_match.group(1).strip()
            
        protein_qual = re.search(r"protein.*?(trace|1\+|2\+|3\+|4\+|negative|positive)", text_lower)
        if protein_qual:
            findings["protein_urine_qual"] = protein_qual.group(1)
            
        confidence = 0.8 if len(findings) > 0 else 0.2
        doc_date = self.extract_date(extracted_text)
        
        return self._build_result(
            document_type="urine_report",
            findings=findings,
            clinical_observations=[],
            raw_text=extracted_text,
            confidence=confidence,
            warnings=[],
            document_date=doc_date
        )
