import re
from typing import List, Dict, Any

class NLPService:
    def __init__(self):
        self.hpo_map = {
            "tremor": "HP:0001337",
            "seizure": "HP:0001250", "seizures": "HP:0001250",
            "ataxia": "HP:0001251",
            "dystonia": "HP:0001332",
            "spasticity": "HP:0001257",
            "neuropathy": "HP:0009830", "peripheral neuropathy": "HP:0009830",
            "hepatomegaly": "HP:0002240", "enlarged liver": "HP:0002240",
            "splenomegaly": "HP:0001744", "enlarged spleen": "HP:0001744",
            "jaundice": "HP:0000952", "icterus": "HP:0000952",
            "anemia": "HP:0001903",
            "thrombocytopenia": "HP:0001873",
            "fatigue": "HP:0001254", "weakness": "HP:0001254",
            "kayser-fleischer rings": "HP:0002613", "kf rings": "HP:0002613",
            "asterixis": "HP:0040141",
            "dysarthria": "HP:0001260",
            "cognitive decline": "HP:0001268", "dementia": "HP:0001268",
            "depression": "HP:0000708", "psychiatric": "HP:0000708",
            "weight loss": "HP:0001824",
            "abdominal pain": "HP:0002027",
            "bone pain": "HP:0002653",
            "ascites": "HP:0001541",
            "edema": "HP:0000969", "swelling": "HP:0000969",
            "cardiomyopathy": "HP:0001638",
            "myopathy": "HP:0003198", "muscle weakness": "HP:0003198",
            "hearing loss": "HP:0000365",
            "vision loss": "HP:0000505",
            "short stature": "HP:0004322",
            "developmental delay": "HP:0001263",
            "intellectual disability": "HP:0001249",
            "cherry red spot": "HP:0010729",
            "angiokeratoma": "HP:0001014",
            "corneal opacity": "HP:0007957",
            "coarse facial features": "HP:0000280",
            "dysostosis multiplex": "HP:0000943",
            "joint stiffness": "HP:0001387",
            "organomegaly": "HP:0001438"
        }

    def extract_hpo_terms(self, text: str) -> List[Dict[str, str]]:
        text_lower = text.lower()
        found = []
        for term, hpo_id in self.hpo_map.items():
            if term in text_lower:
                found.append({"term": term, "hpo_id": hpo_id})
        return found

    def extract_symptoms(self, text: str) -> List[str]:
        text_lower = text.lower()
        symptoms = []
        
        patterns = [
            r"complains of (.*?)(?:\.|,|$)",
            r"presenting with (.*?)(?:\.|,|$)",
            r"symptoms include (.*?)(?:\.|,|$)"
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text_lower)
            for match in matches:
                # Basic cleanup
                cleaned = match.strip()
                if cleaned:
                    symptoms.append(cleaned)
                    
        return symptoms

    def calculate_symptom_score(self, symptoms: List[str], disease_hpo_terms: List[str]) -> float:
        symptom_text = " ".join(symptoms).lower()
        matched_hpo = set()
        
        for term, hpo_id in self.hpo_map.items():
            if term in symptom_text and hpo_id in disease_hpo_terms:
                matched_hpo.add(hpo_id)
                
        score = len(matched_hpo) * 0.05
        return min(0.25, score)

    def calculate_clinical_observation_score(self, observations: List[str], disease_hpo_terms: List[str]) -> float:
        obs_text = " ".join(observations).lower()
        matched_hpo = set()
        
        for term, hpo_id in self.hpo_map.items():
            if term in obs_text and hpo_id in disease_hpo_terms:
                matched_hpo.add(hpo_id)
                
        score = len(matched_hpo) * 0.08
        return min(0.30, score)
