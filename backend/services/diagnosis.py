import os
import json
from pathlib import Path

class DiagnosisEngine:
  def __init__(self):
    data_dir = Path(__file__).parent.parent / "data"
    with open(data_dir / "disease_kb.json", "r") as f:
        self.diseases = json.load(f)
    with open(data_dir / "reference_ranges.json", "r") as f:
        self.reference_ranges = json.load(f)
    
    # Load ML model (XGBoost)
    try:
        from ml.predict import get_predictor
        self.ml_predictor = get_predictor()
    except Exception as e:
        print(f"[ML] Could not load predictor: {e}")
        self.ml_predictor = None

  def diagnose_single(self, normalized_markers: dict, symptoms: list = None, age: int = None, sex: str = None) -> list:
    """Approach 1: Single blood report diagnosis."""
    results = []
    for disease_name, disease_info in self.diseases.items():
      score = 0.0
      evidence = {"blood_markers": [], "symptoms": [], "radiology": [], "pathology": [], "genetic": [], "medication": [], "clinical": []}
      
      # Score blood markers
      for marker, expected_status in disease_info.get("marker_patterns", {}).items():
        if marker in normalized_markers:
          marker_data = normalized_markers[marker]
          if marker_data.get("status") == expected_status:
            # Base score per matching marker
            base = 0.15
            # Bonus for fold change > 2
            fold = marker_data.get("fold_change", 1.0)
            if fold and fold > 2:
              base += 0.05
            if fold and fold > 5:
              base += 0.05
            score += base
            evidence["blood_markers"].append({
              "marker": marker,
              "value": marker_data.get("value"),
              "status": marker_data.get("status"),
              "fold_change": fold
            })
      
      # Score symptoms (HPO matching)
      if symptoms:
        from .nlp import NLPService
        nlp = NLPService()
        hpo_terms = [nlp.extract_hpo_terms(s) for s in symptoms]
        flat_hpo = [h["hpo_id"] for sublist in hpo_terms for h in sublist]
        disease_hpo = disease_info.get("hpo_terms", [])
        matching = len(set(flat_hpo) & set(disease_hpo))
        symptom_score = min(matching * 0.05, 0.25)
        score += symptom_score
        if matching > 0:
          evidence["symptoms"] = [{"matched_hpo": list(set(flat_hpo) & set(disease_hpo)), "count": matching}]
      
      score = min(score, 1.0)
      if score >= 0.1:  # Only include if there's some evidence
        results.append({
          "disease": disease_name,
          "orpha_code": disease_info.get("orpha_code"),
          "score": round(score, 4),
          "confidence_label": self._get_confidence_label(score),
          "evidence": evidence,
          "description": disease_info.get("description", "")
        })
    
    # ML BOOST: Use XGBoost predictions to boost/add results
    if self.ml_predictor and normalized_markers:
      raw_values = {}
      for marker, data in normalized_markers.items():
          if isinstance(data, dict) and "value" in data:
              raw_values[marker] = data["value"]
          elif isinstance(data, (int, float)):
              raw_values[marker] = data
      
      if raw_values:
          ml_predictions = self.ml_predictor.predict(raw_values, top_n=10)
          for ml_pred in ml_predictions:
              ml_disease = ml_pred["disease"]
              ml_score = ml_pred["ml_score"]
              
              # Find if this disease already exists in results
              existing = next((r for r in results if r["disease"].lower() == ml_disease.lower()), None)
              if existing:
                  # Boost existing score by up to 0.15 based on ML confidence
                  boost = min(ml_score * 0.15, 0.15)
                  existing["score"] = round(min(existing["score"] + boost, 0.96), 4)
                  existing["confidence_label"] = self._get_confidence_label(existing["score"])
                  existing["evidence"]["ml_prediction"] = {"ml_score": ml_score, "boost": round(boost, 4)}
              elif ml_score > 0.1:
                  # Add new result from ML prediction
                  disease_info = self.diseases.get(ml_disease, {})
                  results.append({
                      "disease": ml_disease,
                      "orpha_code": disease_info.get("orpha_code", ""),
                      "score": round(min(ml_score * 0.5, 0.40), 4),
                      "confidence_label": "ML-detected pattern, clinical correlation needed",
                      "evidence": {"blood_markers": [], "symptoms": [], "radiology": [], "pathology": [], "genetic": [], "medication": [], "clinical": [], "ml_prediction": {"ml_score": ml_score}},
                      "description": disease_info.get("description", "")
                  })
    
    results.sort(key=lambda x: x["score"], reverse=True)
    return results

  def diagnose_comprehensive(self, patient_profile: dict) -> list:
    """Approach 2: Full case file diagnosis using unified patient evidence profile."""
    results = []
    confirmed_diseases = set()
    
    # STEP 0: Check genetic findings first
    genetic_findings = patient_profile.get("genetic_findings", [])
    for gf in genetic_findings:
      if gf.get("is_diagnostic"):
        disease = gf.get("disease_match") or gf.get("disease")
        if not disease:
          continue
        if disease.lower() in confirmed_diseases:
          # Disease already confirmed by another variant, just add this variant
          existing = next((r for r in results if r["disease"].lower() == disease.lower()), None)
          if existing:
            existing["evidence"]["genetic"].append(gf)
        else:
          confirmed_diseases.add(disease.lower())
          results.append({
            "disease": disease,
            "orpha_code": gf.get("orpha_code", ""),
            "score": 0.97,
            "confidence_label": "Genetically confirmed",
            "evidence": {
              "genetic": [gf],
              "blood_markers": [],
              "symptoms": [],
              "radiology": [],
              "pathology": [],
              "medication": [],
              "clinical": [],
              "urine": [],
              "trends": []
            },
            "description": self.diseases.get(disease, {}).get("description", "")
          })
    
    # Score all diseases
    for disease_name, disease_info in self.diseases.items():
      if disease_name.lower() in confirmed_diseases:
        # Already confirmed genetically, but still add supporting evidence to existing result
        existing = next((r for r in results if r["disease"].lower() == disease_name.lower()), None)
        if existing:
          self._add_supporting_evidence(existing, patient_profile, disease_info)
        continue
      
      score = 0.0
      evidence = {
        "blood_markers": [], "urine": [], "symptoms": [],
        "radiology": [], "pathology": [], "genetic": [],
        "medication": [], "clinical": [], "trends": []
      }
      
      # STEP 1: Check pathology findings
      for pf in patient_profile.get("pathology_findings", []):
        finding = pf.get("finding", "")
        value = pf.get("value")
        if finding == "liver_copper_elevated" and value and value > 250:
          if disease_name == "Wilson Disease":
            score += 0.8
            evidence["pathology"].append(pf)
        elif finding == "liver_iron_elevated" and value:
          if disease_name == "Hemochromatosis":
            score += 0.7
            evidence["pathology"].append(pf)
        elif finding == "pas_positive_macrophages":
          if disease_name == "Gaucher Disease":
            score += 0.7
            evidence["pathology"].append(pf)
        elif finding == "foamy_macrophages":
          if "Niemann-Pick" in disease_name:
            score += 0.7
            evidence["pathology"].append(pf)
        elif finding == "hemosiderin_deposits":
          if disease_name == "Hemochromatosis":
            score += 0.6
            evidence["pathology"].append(pf)
        elif finding == "copper_associated_protein":
          if disease_name == "Wilson Disease":
            score += 0.5
            evidence["pathology"].append(pf)
      
      # STEP 2: Check medication evidence
      for me in patient_profile.get("medication_evidence", []):
        implied = me.get("implied_disease") or ""
        if isinstance(implied, list):
          if disease_name in implied or any(disease_name in str(d) for d in implied if d):
            med_weight = min(me.get("weight", 0.6), 0.6)
            score += med_weight
            evidence["medication"].append(me)
        elif implied and (disease_name.lower() in implied.lower() or implied.lower() in disease_name.lower()):
          med_weight = min(me.get("weight", 0.6), 0.6)
          score += med_weight
          evidence["medication"].append(me)
        elif not implied and me.get("orpha_code"):
          # Match by orpha code if disease name not available
          orpha = me.get("orpha_code", "")
          if isinstance(orpha, str) and orpha == disease_info.get("orpha_code"):
            med_weight = min(me.get("weight", 0.6), 0.6)
            score += med_weight
            evidence["medication"].append(me)
      
      # STEP 3: Standard marker scoring (blood + urine)
      blood_markers = patient_profile.get("blood_markers", {})
      urine_markers = patient_profile.get("urine_markers", {})
      all_markers = {**blood_markers, **urine_markers}
      
      for marker, expected_status in disease_info.get("marker_patterns", {}).items():
        if marker in all_markers:
          marker_data = all_markers[marker]
          if marker_data.get("status") == expected_status:
            base = 0.15
            fold = marker_data.get("fold_change", 1.0)
            if fold and fold > 2:
              base += 0.05
            if fold and fold > 5:
              base += 0.05
            score += base
            marker_type = "urine" if marker in urine_markers else "blood_markers"
            evidence[marker_type].append({
              "marker": marker,
              "value": marker_data.get("value"),
              "status": marker_data.get("status"),
              "fold_change": fold
            })
      
      # STEP 4: Radiology finding score
      radiology_score = 0.0
      disease_hpo = set(disease_info.get("hpo_terms", []))
      for rf in patient_profile.get("radiology_findings", []):
        if rf.get("hpo") in disease_hpo:
          radiology_score += 0.1
          evidence["radiology"].append(rf)
      score += min(radiology_score, 0.25)
      
      # STEP 5: Clinical observation score (0.08 per term, max 0.3)
      clinical_score = 0.0
      for hpo in patient_profile.get("hpo_terms", []):
        if hpo in disease_hpo:
          clinical_score += 0.08
          evidence["clinical"].append({"hpo_term": hpo})
      score += min(clinical_score, 0.30)
      
      # STEP 6: Longitudinal trend bonus
      trend_score = 0.0
      trend_analysis = patient_profile.get("longitudinal_trends", {}).get("trend_analysis", {})
      if not trend_analysis:
        trend_analysis = patient_profile.get("trend_analysis", {})
      for marker, trend in trend_analysis.items():
        if marker in disease_info.get("marker_patterns", {}):
          expected = disease_info["marker_patterns"][marker]
          direction = trend.get("direction", "")
          if (expected == "HIGH" and direction == "rising") or (expected == "LOW" and direction == "falling"):
            trend_score += 0.1
            evidence["trends"].append({"marker": marker, "direction": direction, "change_percent": trend.get("change_percent")})
      score += min(trend_score, 0.15)
      
      # Cap total score
      score = min(score, 0.96)  # 0.97+ reserved for genetic confirmation
      
      if score >= 0.1:
        results.append({
          "disease": disease_name,
          "orpha_code": disease_info.get("orpha_code"),
          "score": round(score, 4),
          "confidence_label": self._get_confidence_label(score),
          "evidence": evidence,
          "description": disease_info.get("description", "")
        })
    
    results.sort(key=lambda x: x["score"], reverse=True)
    return results
  
  def _add_supporting_evidence(self, result: dict, profile: dict, disease_info: dict):
    """Add supporting evidence to an already-confirmed genetic result."""
    blood = profile.get("blood_markers", {})
    for marker, expected in disease_info.get("marker_patterns", {}).items():
      if marker in blood and blood[marker].get("status") == expected:
        result["evidence"]["blood_markers"].append({
          "marker": marker,
          "value": blood[marker].get("value"),
          "status": blood[marker].get("status"),
          "fold_change": blood[marker].get("fold_change")
        })
    
    disease_hpo = set(disease_info.get("hpo_terms", []))
    for rf in profile.get("radiology_findings", []):
      if rf.get("hpo") in disease_hpo:
        result["evidence"]["radiology"].append(rf)
    
    for hpo in profile.get("hpo_terms", []):
      if hpo in disease_hpo:
        result["evidence"]["clinical"].append({"hpo_term": hpo})
    
    for me in profile.get("medication_evidence", []):
      implied = me.get("implied_disease", "")
      disease = result["disease"]
      if isinstance(implied, str) and disease.lower() in implied.lower():
        result["evidence"]["medication"].append(me)
    
    for pf in profile.get("pathology_findings", []):
      result["evidence"]["pathology"].append(pf)

  @staticmethod
  def _get_confidence_label(score: float) -> str:
    if score >= 0.97:
      return "Genetically confirmed"
    elif score >= 0.85:
      return "Very strong pattern, high clinical suspicion"
    elif score >= 0.70:
      return "Strong pattern, specialist referral recommended"
    elif score >= 0.50:
      return "Moderate pattern, clinical correlation needed"
    elif score >= 0.30:
      return "Weak pattern, further testing advised"
    else:
      return "Insufficient evidence"
