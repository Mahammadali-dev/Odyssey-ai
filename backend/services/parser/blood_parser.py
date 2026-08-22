import os, sys, re, json
from pathlib import Path
from typing import Dict, List, Optional, Any

try:
    from ..parser.base_parser import BaseParser
except ImportError:
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from services.parser.base_parser import BaseParser

DATA_DIR = Path(__file__).parent.parent.parent / 'data'

class BloodParser(BaseParser):
    INLINE_SYNONYMS = {
        "wbc": ["wbc", "white blood cell", "total leucocyte count", "tlc"],
        "rbc": ["rbc", "red blood cell"],
        "platelet": ["platelet", "plt", "platelet count"],
        "mcv": ["mcv", "mean corpuscular volume"],
        "mch": ["mch", "mean corpuscular hemoglobin"],
        "mchc": ["mchc"],
        "rdw": ["rdw", "red cell distribution width"],
        "esr": ["esr", "erythrocyte sedimentation rate"],
        "creatinine": ["creatinine", "serum creatinine"],
        "urea": ["urea", "blood urea"],
        "uric_acid": ["uric_acid", "uric acid", "serum uric acid"],
        "sodium": ["sodium", "na", "serum sodium"],
        "potassium": ["potassium", "k", "serum potassium"],
        "calcium": ["calcium", "serum calcium", "total calcium"],
        "phosphorus": ["phosphorus", "serum phosphorus", "phosphate"],
        "alkaline_phosphatase": ["alkaline_phosphatase", "alp", "alkaline phosphatase"],
        "ggt": ["ggt", "gamma gt", "gamma glutamyl"],
        "ldh": ["ldh", "lactate dehydrogenase"],
        "total_protein": ["total_protein", "total protein", "serum protein"],
        "albumin": ["albumin", "serum albumin"],
        "globulin": ["globulin"],
        "bilirubin_direct": ["bilirubin_direct", "direct bilirubin", "conjugated bilirubin"],
        "tsh": ["tsh", "thyroid stimulating"],
        "t3": ["t3", "triiodothyronine"],
        "t4": ["t4", "thyroxine"],
        "iron": ["iron", "serum iron"],
        "tibc": ["tibc", "total iron binding"],
        "transferrin_saturation": ["transferrin_saturation", "transferrin saturation", "tsat"],
        "vitamin_b12": ["vitamin_b12", "vitamin b12", "b12"],
        "folate": ["folate", "folic acid"],
        "vitamin_d": ["vitamin_d", "25-hydroxy vitamin d", "vitamin d total"],
        "hba1c": ["hba1c", "glycated hemoglobin", "hb a1c"],
        "fasting_glucose": ["fasting_glucose", "fasting blood sugar", "fbs", "fasting glucose"],
        "inr": ["inr", "international normalized ratio"],
        "pt": ["pt", "prothrombin time"],
        "aptt": ["aptt", "activated partial thromboplastin"],
        "fibrinogen": ["fibrinogen"],
        "reticulocyte": ["reticulocyte", "retic count"],
        "haptoglobin": ["haptoglobin"],
        "coombs": ["coombs", "direct coombs", "dat"],
        "crp": ["crp", "c-reactive protein"],
        "ana": ["ana", "antinuclear antibody"],
        "anca": ["anca"],
        "anti_dsdna": ["anti_dsdna", "anti ds-dna"],
        "complement_c3": ["complement_c3", "c3"],
        "complement_c4": ["complement_c4", "c4"],
        "ige": ["ige", "immunoglobulin e"],
        "alpha_fetoprotein": ["alpha_fetoprotein", "afp", "alpha fetoprotein"],
        "cea": ["cea", "carcinoembryonic"],
        "ca_125": ["ca_125", "ca125", "ca 125"],
        "psa": ["psa", "prostate specific antigen"],
        "lpa": ["lpa", "lipoprotein a"],
        "homocysteine": ["homocysteine"],
        "ammonia": ["ammonia", "serum ammonia"],
        "lactate": ["lactate", "serum lactate", "lactic acid"],
        "copper": ["copper", "serum copper"],
        "zinc": ["zinc", "serum zinc"],
        "ceruloplasmin": ["ceruloplasmin"],
        "ferritin": ["ferritin"]
    }

    def __init__(self):
        super().__init__()
        self.marker_synonyms = dict(self.INLINE_SYNONYMS)
        self.reference_ranges = {}
        
        try:
            marker_file = DATA_DIR / 'marker_synonyms.json'
            if marker_file.exists():
                with open(marker_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for k, v in data.items():
                        if k in self.marker_synonyms:
                            self.marker_synonyms[k].extend(v)
                        else:
                            self.marker_synonyms[k] = v
        except Exception:
            pass

        try:
            ref_file = DATA_DIR / 'reference_ranges.json'
            if ref_file.exists():
                with open(ref_file, 'r', encoding='utf-8') as f:
                    self.reference_ranges = json.load(f)
        except Exception:
            pass

    def parse(self, file_path: str, extracted_text: str = None) -> dict:
        if extracted_text is None:
            extracted_text = self.extract_text_from_file(file_path)
            
        text_lower = extracted_text.lower()
        findings = {}
        
        for marker, synonyms in self.marker_synonyms.items():
            for synonym in synonyms:
                pattern = rf"(?:{re.escape(synonym)})\s*[:\-]?\s*(\d+\.?\d*)"
                match = re.search(pattern, text_lower)
                if match:
                    try:
                        findings[marker] = float(match.group(1))
                        break
                    except ValueError:
                        pass
                        
        clinical_observations = []
        condition_patterns = {
            "anemia": ["anemia"],
            "thrombocytopenia": ["thrombocytopenia"],
            "leukocytosis": ["leukocytosis"]
        }
        for obs, patterns in condition_patterns.items():
            for p in patterns:
                if re.search(r'\b' + re.escape(p) + r'\b', text_lower):
                    clinical_observations.append(obs)
                    break
                    
        confidence = min(0.9, len(findings) * 0.1)
        doc_date = self.extract_date(extracted_text)
        
        return self._build_result(
            document_type="blood_report",
            findings=findings,
            clinical_observations=clinical_observations,
            raw_text=extracted_text,
            confidence=confidence,
            warnings=[],
            document_date=doc_date
        )
