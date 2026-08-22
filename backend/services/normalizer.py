import json
import os
from typing import Dict, Any, Optional

UNIT_CONVERSION = {
    "ferritin": {"from": "mcg/L", "to": "ng/mL", "factor": 1.0},
    "hemoglobin": {"from": "g/L", "to": "g/dL", "factor": 0.1},
    "bilirubin": {"from": "umol/L", "to": "mg/dL", "factor": 1/17.1},
    "creatinine": {"from": "umol/L", "to": "mg/dL", "factor": 1/88.4},
    "glucose": {"from": "mmol/L", "to": "mg/dL", "factor": 18.0},
    "cholesterol": {"from": "mmol/L", "to": "mg/dL", "factor": 38.67},
    "calcium": {"from": "mmol/L", "to": "mg/dL", "factor": 4.0},
    "urea": {"from": "mmol/L", "to": "mg/dL", "factor": 2.8},
    "iron": {"from": "umol/L", "to": "mcg/dL", "factor": 5.585},
    "copper": {"from": "umol/L", "to": "mcg/dL", "factor": 6.355}
}

# Dummy reference ranges for fallback
DEFAULT_REFERENCE_RANGES = {
    "ferritin": {"min": 12.0, "max": 300.0, "unit": "ng/mL"},
    "hemoglobin": {"min": 12.0, "max": 17.5, "unit": "g/dL"},
    "bilirubin": {"min": 0.1, "max": 1.2, "unit": "mg/dL"},
    "creatinine": {"min": 0.6, "max": 1.2, "unit": "mg/dL"},
    "glucose": {"min": 70.0, "max": 99.0, "unit": "mg/dL"},
    "cholesterol": {"min": 125.0, "max": 200.0, "unit": "mg/dL"},
    "calcium": {"min": 8.5, "max": 10.5, "unit": "mg/dL"},
    "urea": {"min": 7.0, "max": 20.0, "unit": "mg/dL"},
    "iron": {"min": 60.0, "max": 170.0, "unit": "mcg/dL"},
    "copper": {"min": 70.0, "max": 140.0, "unit": "mcg/dL"},
    "platelet": {"min": 150000.0, "max": 450000.0, "unit": "cells/mcL"},
    "potassium": {"min": 3.5, "max": 5.0, "unit": "mmol/L"},
    "sodium": {"min": 135.0, "max": 145.0, "unit": "mmol/L"},
    "bilirubin_total": {"min": 0.1, "max": 1.2, "unit": "mg/dL"},
    "inr": {"min": 0.8, "max": 1.1, "unit": "ratio"}
}

def load_reference_ranges() -> Dict[str, Any]:
    try:
        path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'reference_ranges.json')
        with open(path, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return DEFAULT_REFERENCE_RANGES

REFERENCE_RANGES = load_reference_ranges()

def is_critical(marker: str, value: float) -> bool:
    marker_lower = marker.lower()
    if marker_lower == "hemoglobin":
        return value < 7.0 or value > 20.0
    if marker_lower == "platelet":
        return value < 50000 or value > 1000000
    if marker_lower == "potassium":
        return value < 2.5 or value > 6.5
    if marker_lower == "sodium":
        return value < 120 or value > 160
    if marker_lower == "creatinine":
        return value > 10.0
    if marker_lower == "bilirubin_total":
        return value > 15.0
    if marker_lower == "inr":
        return value > 4.0
    if marker_lower == "glucose":
        return value < 40 or value > 500
    return False

def normalize_value(marker: str, value: float, unit: Optional[str] = None) -> Dict[str, Any]:
    marker_lower = marker.lower()
    canon_val = value
    canon_unit = unit
    
    if marker_lower in UNIT_CONVERSION:
        conv = UNIT_CONVERSION[marker_lower]
        if unit == conv["from"]:
            canon_val = value * conv["factor"]
            canon_unit = conv["to"]
    
    ref = REFERENCE_RANGES.get(marker_lower, None)
    if not ref:
        return {
            "value": canon_val,
            "canonical_unit": canon_unit,
            "status": "NORMAL",
            "reference_min": 0.0,
            "reference_max": 0.0,
            "fold_change": None
        }
        
    ref_min = ref["min"]
    ref_max = ref["max"]
    
    status = "NORMAL"
    if canon_val < ref_min * 0.5:
        status = "CRITICAL_LOW"
    elif canon_val < ref_min:
        status = "LOW"
    elif canon_val > ref_max * 3.0:
        status = "CRITICAL_HIGH"
    elif canon_val > ref_max:
        status = "HIGH"
        
    if is_critical(marker_lower, canon_val):
        if canon_val < ref_min:
            status = "CRITICAL_LOW"
        else:
            status = "CRITICAL_HIGH"
            
    fold_change = None
    if canon_val > ref_max:
        fold_change = canon_val / ref_max
    elif canon_val < ref_min and canon_val > 0:
        fold_change = ref_min / canon_val
        
    return {
        "value": canon_val,
        "canonical_unit": canon_unit or ref.get("unit", ""),
        "status": status,
        "reference_min": ref_min,
        "reference_max": ref_max,
        "fold_change": fold_change
    }

def normalize_markers(findings: Dict[str, Any]) -> Dict[str, Any]:
    normalized = {}
    for marker, data in findings.items():
        if isinstance(data, dict) and "value" in data:
            try:
                val = float(data["value"])
                normalized[marker] = normalize_value(marker, val, data.get("unit"))
            except ValueError:
                normalized[marker] = data
        else:
            try:
                val = float(data)
                normalized[marker] = normalize_value(marker, val)
            except ValueError:
                normalized[marker] = data
    return normalized
