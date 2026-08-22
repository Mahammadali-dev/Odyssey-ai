"""
End-to-end test for the Rare Disease Diagnostic AI.
Tests both Approach 1 (single report) and Approach 2 (case file) using the
Wilson Disease demo patient case.
"""

import os
import sys
import json
import tempfile

# Test using direct module imports (no server needed)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from services.document_classifier import classify_document
from services.parser.blood_parser import BloodParser
from services.parser.urine_parser import UrineParser
from services.parser.radiology_parser import RadiologyParser
from services.parser.pathology_parser import PathologyParser
from services.parser.genetics_parser import GeneticsParser
from services.parser.clinical_notes_parser import ClinicalNotesParser
from services.parser.medication_parser import MedicationParser
from services.normalizer import normalize_markers
from services.timeline_builder import TimelineBuilder
from services.cross_document_correlator import CrossDocumentCorrelator
from services.diagnosis import DiagnosisEngine
from services.nlp import NLPService
from services.explainer import DiagnosisExplainer


# ============ DEMO CASE: Wilson Disease Patient ============
# 28-year-old female, 5 years of seeking diagnosis

DEMO_DOCUMENTS = {
    "blood_report_2019.txt": """
PATHOLOGY LABORATORY REPORT
Date: 14/03/2019
Patient: Jane Doe, 28F

Complete Blood Count & Biochemistry:
Hemoglobin: 10.4 g/dL
WBC: 6200 cells/mcL
Platelet: 165000 cells/mcL
ALT (SGPT): 67 U/L
AST (SGOT): 58 U/L
Ceruloplasmin: 12 mg/dL
Ferritin: 480 ng/mL
Bilirubin Total: 1.8 mg/dL
Albumin: 3.2 g/dL
""",
    "ultrasound_2020.txt": """
RADIOLOGY REPORT
Date: 15/06/2020
Ultrasound Abdomen

FINDINGS:
Liver: Mild hepatomegaly. Liver measures 16.2 cm in craniocaudal dimension.
Echotexture appears mildly coarsened. No focal lesion seen.
Spleen: Mild splenomegaly. Spleen measures 13.1 cm.
Kidneys: Normal in size and echotexture bilaterally.
Gallbladder: Normal. No gallstones.
Free fluid: None.

IMPRESSION:
Mild hepatomegaly with coarsened echotexture.
Mild splenomegaly.
""",
    "blood_report_2021.txt": """
PATHOLOGY LABORATORY REPORT
Date: 01/09/2021
Patient: Jane Doe, 28F

Complete Blood Count & Biochemistry:
Hemoglobin: 9.8 g/dL
WBC: 5800 cells/mcL
Platelet: 142000 cells/mcL
ALT (SGPT): 145 U/L
AST (SGOT): 128 U/L
Ceruloplasmin: 8 mg/dL
Serum Copper: 172 mcg/dL
Bilirubin Total: 2.8 mg/dL
Albumin: 2.9 g/dL
INR: 1.4
""",
    "neurology_consult_2021.txt": """
DEPARTMENT OF NEUROLOGY - CONSULTATION NOTE
Date: 15/10/2021

Chief Complaint: Tremor in both hands, difficulty speaking

History of Present Illness:
28-year-old female presents with progressive tremor in bilateral upper limbs
for past 6 months. Also complains of slurred speech and difficulty with
fine motor tasks. Has history of liver disease being evaluated.

Examination:
- Fine tremor bilateral upper limbs, more pronounced with action
- Dysarthria noted on speech assessment
- Kayser-Fleischer rings seen on slit lamp examination by ophthalmology
- Asterixis present
- No focal neurological deficit
- Gait: Mildly unsteady

Impression: Consider Wilson Disease given combination of hepatic disease,
neurological manifestations, and Kayser-Fleischer rings.
Referred to hepatology for further workup.

Previous diagnoses considered: Depression (2019), NAFLD (2020),
Autoimmune hepatitis (2021)
""",
    "mri_brain_2022.txt": """
MRI BRAIN WITH CONTRAST
Date: 10/01/2022

FINDINGS:
T2 hyperintensity in bilateral basal ganglia, particularly
involving the lenticular nucleus and caudate nucleus.
Signal change noted in the putamen bilaterally.
No restricted diffusion. No enhancement with contrast.
Mild cerebral atrophy noted for age.

IMPRESSION:
T2 hyperintense signal changes in bilateral basal ganglia,
particularly lenticular nucleus. Findings consistent with
metabolic encephalopathy. Wilson Disease not excluded.
Clinical correlation recommended.
""",
    "liver_biopsy_2022.txt": """
HISTOPATHOLOGY REPORT
Date: 15/03/2022
Specimen: Liver biopsy (ultrasound guided)

MACROSCOPIC:
Single core of tissue measuring 1.8 cm.

MICROSCOPIC:
Hepatocyte ballooning with scattered Mallory bodies.
Moderate portal inflammation with interface hepatitis.
Steatosis approximately 20%.
Copper stain (Orcein): Positive - copper-associated protein
identified in periportal hepatocytes.
Copper quantification: 287 mcg/g dry weight (normal < 50)
Iron stain (Prussian blue): Negative.
Fibrosis stage: F2 (Metavir)

DIAGNOSIS:
Chronic hepatitis with copper accumulation consistent
with Wilson Disease. Portal fibrosis stage F2.
""",
    "genetic_report_2023.txt": """
CLINICAL GENETICS LABORATORY REPORT
Date: 20/02/2023

TEST: Targeted sequencing of ATP7B gene (Wilson Disease panel)
METHODOLOGY: Next generation sequencing with Sanger confirmation

RESULTS:
Variant 1: ATP7B c.3207C>A (p.His1069Gln)
Classification: Pathogenic (ACMG Class 5)
Zygosity: Heterozygous
Population frequency: 0.001 (gnomAD)

Variant 2: ATP7B c.2333G>T (p.Arg778Leu)
Classification: Pathogenic (ACMG Class 5)
Zygosity: Heterozygous

Compound heterozygous state confirmed.

INTERPRETATION:
Two pathogenic variants identified in the ATP7B gene in compound
heterozygous configuration. This result is consistent with a
diagnosis of Wilson Disease (OMIM 277900, ORPHA 905).
Autosomal recessive inheritance pattern confirmed.

Genetic counseling recommended for family members.
""",
    "medications_2023.txt": """
CURRENT MEDICATION LIST
Date: 01/08/2023
Patient: Jane Doe

1. Tab Trientine 250mg - twice daily (for Wilson Disease)
2. Tab Zinc Acetate 50mg - three times daily (maintenance therapy)
3. Tab Vitamin E 400 IU - once daily
4. Tab Folic Acid 5mg - once daily
"""
}


def create_test_files():
    """Create temporary test files."""
    temp_dir = tempfile.mkdtemp(prefix="raredx_test_")
    file_paths = {}
    for filename, content in DEMO_DOCUMENTS.items():
        path = os.path.join(temp_dir, filename)
        with open(path, 'w') as f:
            f.write(content)
        file_paths[filename] = path
    return temp_dir, file_paths


def test_document_classifier(file_paths):
    """Test document classification."""
    print("\n" + "="*60)
    print("TEST 1: Document Classification")
    print("="*60)
    
    expected_types = {
        "blood_report_2019.txt": "blood_report",
        "ultrasound_2020.txt": "radiology_report",
        "blood_report_2021.txt": "blood_report",
        "neurology_consult_2021.txt": "clinical_notes",
        "mri_brain_2022.txt": "radiology_report",
        "liver_biopsy_2022.txt": "pathology_report",
        "genetic_report_2023.txt": "genetic_report",
        "medications_2023.txt": "medication_history",
    }
    
    correct = 0
    total = len(expected_types)
    
    for filename, path in file_paths.items():
        with open(path, 'r') as f:
            text = f.read()
        result = classify_document(path, filename, text[:500])
        detected = result["document_type"]
        expected = expected_types.get(filename, "unknown")
        status = "PASS" if detected == expected else "FAIL"
        if detected == expected:
            correct += 1
        print(f"  {status}: {filename} -> {detected} (expected: {expected})")
    
    print(f"\n  Classification accuracy: {correct}/{total}")
    return correct == total


def test_parsers(file_paths):
    """Test individual parsers."""
    print("\n" + "="*60)
    print("TEST 2: Individual Parsers")
    print("="*60)
    
    # Test blood parser
    bp = BloodParser()
    with open(file_paths["blood_report_2021.txt"], 'r') as f:
        text = f.read()
    result = bp.parse(file_paths["blood_report_2021.txt"], extracted_text=text)
    findings = result.get("findings", {})
    print(f"\n  Blood Parser (2021 report):")
    print(f"    Findings: {json.dumps(findings, indent=6, default=str)[:300]}")
    
    # Test radiology parser
    rp = RadiologyParser()
    with open(file_paths["ultrasound_2020.txt"], 'r') as f:
        text = f.read()
    result = rp.parse(file_paths["ultrasound_2020.txt"], extracted_text=text)
    findings = result.get("findings", {})
    print(f"\n  Radiology Parser (ultrasound):")
    print(f"    Findings: {json.dumps(findings, indent=6, default=str)[:300]}")
    
    # Test genetics parser
    gp = GeneticsParser()
    with open(file_paths["genetic_report_2023.txt"], 'r') as f:
        text = f.read()
    result = gp.parse(file_paths["genetic_report_2023.txt"], extracted_text=text)
    findings = result.get("findings", {})
    print(f"\n  Genetics Parser:")
    print(f"    Findings: {json.dumps(findings, indent=6, default=str)[:500]}")
    
    # Test pathology parser
    pp = PathologyParser()
    with open(file_paths["liver_biopsy_2022.txt"], 'r') as f:
        text = f.read()
    result = pp.parse(file_paths["liver_biopsy_2022.txt"], extracted_text=text)
    findings = result.get("findings", {})
    print(f"\n  Pathology Parser:")
    print(f"    Findings: {json.dumps(findings, indent=6, default=str)[:500]}")
    
    # Test clinical notes parser
    cn = ClinicalNotesParser()
    with open(file_paths["neurology_consult_2021.txt"], 'r') as f:
        text = f.read()
    result = cn.parse(file_paths["neurology_consult_2021.txt"], extracted_text=text)
    findings = result.get("findings", {})
    print(f"\n  Clinical Notes Parser:")
    print(f"    HPO terms: {json.dumps(findings.get('hpo_terms', {}), indent=6, default=str)[:300]}")
    
    # Test medication parser
    mp = MedicationParser()
    with open(file_paths["medications_2023.txt"], 'r') as f:
        text = f.read()
    result = mp.parse(file_paths["medications_2023.txt"], extracted_text=text)
    findings = result.get("findings", {})
    print(f"\n  Medication Parser:")
    print(f"    Findings: {json.dumps(findings, indent=6, default=str)[:500]}")


def test_single_report_diagnosis(file_paths):
    """Test Approach 1: Single blood report diagnosis."""
    print("\n" + "="*60)
    print("TEST 3: Approach 1 - Single Blood Report Diagnosis")
    print("="*60)
    
    bp = BloodParser()
    with open(file_paths["blood_report_2021.txt"], 'r') as f:
        text = f.read()
    parsed = bp.parse(file_paths["blood_report_2021.txt"], extracted_text=text)
    
    normalized = normalize_markers(parsed.get("findings", {}))
    print(f"\n  Normalized markers:")
    for marker, data in normalized.items():
        if isinstance(data, dict):
            print(f"    {marker}: {data.get('value')} ({data.get('status')})")
    
    engine = DiagnosisEngine()
    results = engine.diagnose_single(normalized, symptoms=["tremor", "jaundice"])
    
    print(f"\n  Diagnosis results:")
    for r in results[:3]:
        print(f"    {r['disease']}: {r['score']:.4f} - {r['confidence_label']}")
    
    return results


def test_comprehensive_case_file(file_paths):
    """Test Approach 2: Comprehensive case file analysis."""
    print("\n" + "="*60)
    print("TEST 4: Approach 2 - Comprehensive Case File (Wilson Disease)")
    print("="*60)
    
    # Parse all documents
    parsers = {
        "blood_report_2019.txt": BloodParser(),
        "ultrasound_2020.txt": RadiologyParser(),
        "blood_report_2021.txt": BloodParser(),
        "neurology_consult_2021.txt": ClinicalNotesParser(),
        "mri_brain_2022.txt": RadiologyParser(),
        "liver_biopsy_2022.txt": PathologyParser(),
        "genetic_report_2023.txt": GeneticsParser(),
        "medications_2023.txt": MedicationParser(),
    }
    
    parsed_results = []
    for filename, parser in parsers.items():
        path = file_paths[filename]
        with open(path, 'r') as f:
            text = f.read()
        
        # Classify
        classification = classify_document(path, filename, text[:500])
        
        # Parse
        result = parser.parse(path, extracted_text=text)
        result["source_filename"] = filename
        result["classification"] = classification
        parsed_results.append(result)
        print(f"  Parsed: {filename} -> {result.get('document_type', 'unknown')}, "
              f"date={result.get('document_date', 'none')}, "
              f"findings={len(result.get('findings', {}))}")
    
    # Build timeline
    print(f"\n  Building timeline from {len(parsed_results)} documents...")
    timeline_builder = TimelineBuilder()
    timeline_data = timeline_builder.build(parsed_results)
    
    timeline = timeline_data.get("timeline", [])
    print(f"  Timeline entries: {len(timeline)}")
    for entry in timeline:
        print(f"    {entry.get('date', 'unknown')}: {entry.get('document_type', '')} "
              f"from {entry.get('source_filename', '')}")
    
    trends = timeline_data.get("trend_analysis", {})
    if trends:
        print(f"\n  Trend analysis:")
        for marker, trend in trends.items():
            print(f"    {marker}: {trend.get('direction', '')} "
                  f"({trend.get('change_percent', 0):.1f}% change)")
    
    # Cross-document correlation
    print(f"\n  Running cross-document correlation...")
    
    class _NormAdapter:
        def normalize_markers(self, findings):
            return normalize_markers(findings)
    
    correlator = CrossDocumentCorrelator(normalizer=_NormAdapter())
    patient_profile = correlator.correlate(parsed_results, timeline_data)
    
    # Normalize
    blood_norm = normalize_markers(patient_profile.get("blood_markers", {}))
    urine_norm = normalize_markers(patient_profile.get("urine_markers", {}))
    patient_profile["blood_markers"] = blood_norm
    patient_profile["urine_markers"] = urine_norm
    patient_profile["longitudinal_trends"] = timeline_data.get("longitudinal_trends", {})
    patient_profile["trend_analysis"] = timeline_data.get("trend_analysis", {})
    
    print(f"  Genetic findings: {len(patient_profile.get('genetic_findings', []))}")
    print(f"  Pathology findings: {len(patient_profile.get('pathology_findings', []))}")
    print(f"  Radiology findings: {len(patient_profile.get('radiology_findings', []))}")
    print(f"  HPO terms: {patient_profile.get('hpo_terms', [])}")
    print(f"  Medication evidence: {len(patient_profile.get('medication_evidence', []))}")
    
    data_quality = patient_profile.get("data_quality", {})
    print(f"  Data quality: {data_quality.get('completeness_score', 0):.2f}")
    if data_quality.get("missing_high_value_tests"):
        print(f"  Missing tests: {data_quality['missing_high_value_tests']}")
    
    # Run enhanced diagnosis
    print(f"\n  Running enhanced diagnosis engine...")
    engine = DiagnosisEngine()
    results = engine.diagnose_comprehensive(patient_profile)
    
    print(f"\n  {'='*50}")
    print(f"  DIAGNOSIS RESULTS")
    print(f"  {'='*50}")
    
    for i, r in enumerate(results[:5]):
        print(f"\n  #{i+1}: {r['disease']}")
        print(f"       Score: {r['score']:.4f}")
        print(f"       Label: {r['confidence_label']}")
        
        evidence = r.get("evidence", {})
        if evidence.get("genetic"):
            print(f"       Genetic: {json.dumps(evidence['genetic'], default=str)[:200]}")
        if evidence.get("pathology"):
            print(f"       Pathology: {len(evidence['pathology'])} findings")
        if evidence.get("blood_markers"):
            print(f"       Blood: {len(evidence['blood_markers'])} markers")
        if evidence.get("radiology"):
            print(f"       Radiology: {len(evidence['radiology'])} findings")
        if evidence.get("medication"):
            print(f"       Medication: {len(evidence['medication'])} drugs")
        if evidence.get("clinical"):
            print(f"       Clinical: {len(evidence['clinical'])} observations")
    
    # Generate explanation for top result
    if results:
        explainer = DiagnosisExplainer()
        explanation = explainer.explain(
            results[0]["disease"],
            results[0]["score"],
            results[0].get("evidence", {}),
            data_quality
        )
        print(f"\n  {'='*50}")
        print(f"  EXPLANATION FOR TOP RESULT")
        print(f"  {'='*50}")
        print(f"  Summary: {explanation.get('summary', '')}")
        print(f"  Confidence: {explanation.get('confidence_label', '')}")
        print(f"  Urgency: {explanation.get('urgency', '')}")
        print(f"\n  Evidence breakdown:")
        for ev in explanation.get("evidence_breakdown", []):
            print(f"    - {ev}")
        print(f"\n  Action plan:")
        for action in explanation.get("action_plan", []):
            print(f"    - {action}")
    
    # Verify expected outcome
    print(f"\n  {'='*50}")
    print(f"  VERIFICATION")
    print(f"  {'='*50}")
    
    if results and results[0]["disease"].lower() == "wilson disease":
        print(f"  PASS: Wilson Disease is the top diagnosis")
        if results[0]["score"] >= 0.97:
            print(f"  PASS: Score is >= 0.97 (genetically confirmed)")
        else:
            print(f"  NOTE: Score is {results[0]['score']:.4f} (expected >= 0.97)")
    else:
        print(f"  FAIL: Expected Wilson Disease as top diagnosis")
        if results:
            print(f"  Got: {results[0]['disease']} ({results[0]['score']:.4f})")
    
    return results


def main():
    print("Rare Disease Diagnostic AI - End-to-End Test")
    print("=" * 60)
    
    temp_dir, file_paths = create_test_files()
    
    try:
        # Test 1: Classification
        test_document_classifier(file_paths)
        
        # Test 2: Parsers
        test_parsers(file_paths)
        
        # Test 3: Single report
        test_single_report_diagnosis(file_paths)
        
        # Test 4: Comprehensive case file
        test_comprehensive_case_file(file_paths)
        
        print("\n" + "=" * 60)
        print("ALL TESTS COMPLETE")
        print("=" * 60)
    
    finally:
        # Cleanup
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
