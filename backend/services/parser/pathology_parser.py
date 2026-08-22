import os, sys, re, json
from pathlib import Path
from typing import Dict, List, Optional, Any

try:
    from ..parser.base_parser import BaseParser
except ImportError:
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from services.parser.base_parser import BaseParser

DATA_DIR = Path(__file__).parent.parent.parent / 'data'

class PathologyParser(BaseParser):
    def parse(self, file_path: str, extracted_text: str = None) -> dict:
        if extracted_text is None:
            extracted_text = self.extract_text_from_file(file_path)
            
        text_lower = extracted_text.lower()
        findings = {}
        
        copper_match = re.search(r'copper[\s:]+([\d.]+)\s*(?:mcg|μg)/g', text_lower)
        if copper_match:
            try:
                findings['liver_copper'] = float(copper_match.group(1))
            except ValueError:
                pass
                
        iron_match = re.search(r'iron[\s:]+([\d.]+)\s*(?:mcg|μg)/g', text_lower)
        if iron_match:
            try:
                findings['liver_iron'] = float(iron_match.group(1))
            except ValueError:
                pass
                
        fibrosis_match = re.search(r'(?:fibrosis|metavir|ishak)[\s:]*(?:stage\s*|grade\s*)?[Ff]?([0-4])', text_lower)
        if fibrosis_match:
            try:
                findings['fibrosis_stage'] = int(fibrosis_match.group(1))
            except ValueError:
                pass
                
        qualitative = {
            "mallory_bodies": ["mallory", "mallory-denk", "mallory body"],
            "steatohepatitis": ["steatohepatitis", "steatosis with inflammation"],
            "pas_positive_macrophages": ["pas-positive", "pas positive", "diastase resistant"],
            "foamy_macrophages": ["foamy macrophage", "foam cell", "lipid laden"],
            "ring_granulomas": ["ring granuloma", "fibrin ring"],
            "hemosiderin_deposits": ["hemosiderin", "iron stain positive", "prussian blue positive", "iron overload"],
            "copper_associated_protein": ["orcein", "copper.associated", "copper stain positive", "rhodanine positive"],
            "hepatocyte_ballooning": ["ballooning", "hepatocyte ballooning"],
            "necrosis": ["necrosis", "necrotic"],
            "inflammation": ["inflammation", "inflammatory infiltrate", "portal inflammation"]
        }
        
        for k, v in qualitative.items():
            for kw in v:
                if kw in text_lower:
                    findings[k] = True
                    break
            if k not in findings:
                findings[k] = False
                
        confidence = 0.95
        doc_date = self.extract_date(extracted_text)
        
        return self._build_result(
            document_type="pathology_report",
            findings=findings,
            clinical_observations=[],
            raw_text=extracted_text,
            confidence=confidence,
            warnings=[],
            document_date=doc_date
        )
