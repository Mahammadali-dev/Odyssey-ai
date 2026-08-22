import os, sys, re, json
from pathlib import Path
from typing import Dict, List, Optional, Any

try:
    from ..parser.base_parser import BaseParser
except ImportError:
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from services.parser.base_parser import BaseParser

DATA_DIR = Path(__file__).parent.parent.parent / 'data'

class RadiologyParser(BaseParser):
    def __init__(self):
        super().__init__()
        self.radiology_findings = []
        try:
            rad_file = DATA_DIR / 'radiology_findings.json'
            if rad_file.exists():
                with open(rad_file, 'r', encoding='utf-8') as f:
                    self.radiology_findings = json.load(f)
        except Exception:
            pass

    def parse(self, file_path: str, extracted_text: str = None) -> dict:
        if extracted_text is None:
            extracted_text = self.extract_text_from_file(file_path)
            
        text_lower = extracted_text.lower()
        findings_extracted = []
        clinical_observations = []
        
        for finding_name, finding in self.radiology_findings.items():
            patterns = finding.get("patterns", finding.get("pattern", []))
            for p in patterns:
                try:
                    if re.search(p, text_lower, re.IGNORECASE):
                        finding_data = {
                            "finding_name": finding_name,
                            "hpo_term": finding.get("hpo_term")
                        }
                        if finding.get("severity_pattern"):
                            for sev_name, sev_pat in finding["severity_pattern"].items():
                                sev_match = re.search(sev_pat, text_lower, re.IGNORECASE)
                                if sev_match:
                                    finding_data["severity"] = sev_name
                                    break
                        if finding.get("disease_hint"):
                            finding_data["disease_hint"] = finding.get("disease_hint")
                        
                        findings_extracted.append(finding_data)
                        clinical_observations.append(finding_name)
                        break
                except re.error:
                    continue
                    
        measurements = []
        for m in re.finditer(r'(\d+\.?\d*)\s*(cm|mm)', text_lower):
            measurements.append(f"{m.group(1)} {m.group(2)}")
            
        findings = {
            "matched_findings": findings_extracted,
            "measurements": measurements
        }
            
        confidence = 0.85 if findings_extracted else 0.3
        doc_date = self.extract_date(extracted_text)
        
        return self._build_result(
            document_type="radiology_report",
            findings=findings,
            clinical_observations=list(set(clinical_observations)),
            raw_text=extracted_text,
            confidence=confidence,
            warnings=[],
            document_date=doc_date
        )
