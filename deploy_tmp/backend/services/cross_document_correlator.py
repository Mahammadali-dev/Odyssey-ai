"""
Cross-document correlator: reads findings from all document types
and produces a single unified patient evidence profile.
"""

import hashlib
from typing import List, Dict, Any


class CrossDocumentCorrelator:
    def __init__(self, normalizer=None):
        self.normalizer = normalizer

    def correlate(self, parsed_results: List[Dict[str, Any]], timeline_data: Dict[str, Any]) -> Dict[str, Any]:
        blood_markers = {}
        urine_markers = {}
        radiology_findings = []
        pathology_findings = []
        genetic_findings = []
        clinical_observations = []
        hpo_terms = []
        medication_evidence = []
        previous_diagnoses = []

        seen_hashes = set()
        warnings = []

        # Deduplicate by raw_text hash
        unique_results = []
        for result in parsed_results:
            text = result.get("raw_text", "")
            if text:
                doc_hash = hashlib.md5(text.encode('utf-8', errors='ignore')).hexdigest()
                if doc_hash in seen_hashes:
                    warnings.append(f"Duplicate document skipped: {result.get('source_filename')}")
                    continue
                seen_hashes.add(doc_hash)
            unique_results.append(result)

        doc_types_present = set()

        for result in unique_results:
            doc_type = result.get("document_type", "")
            doc_types_present.add(doc_type)
            findings = result.get("findings", {})
            date = result.get("document_date")
            filename = result.get("source_filename", "")

            if doc_type == "blood_report":
                # Blood parser returns findings as {marker_name: value}
                if self.normalizer:
                    norm_findings = self.normalizer.normalize_markers(findings)
                else:
                    norm_findings = {k: {"value": v, "status": "UNKNOWN"} for k, v in findings.items() if isinstance(v, (int, float))}
                for marker, data in norm_findings.items():
                    if isinstance(data, dict):
                        data["date"] = date
                        data["source"] = filename
                    blood_markers[marker] = data

            elif doc_type == "urine_report":
                if self.normalizer:
                    norm_findings = self.normalizer.normalize_markers(findings)
                else:
                    norm_findings = {k: {"value": v, "status": "UNKNOWN"} for k, v in findings.items() if isinstance(v, (int, float))}
                for marker, data in norm_findings.items():
                    if isinstance(data, dict):
                        data["date"] = date
                    urine_markers[marker] = data

            elif doc_type == "radiology_report":
                # Radiology parser returns findings as {matched_findings: [...], measurements: [...]}
                matched = findings.get("matched_findings", [])
                for mf in matched:
                    radiology_findings.append({
                        "finding": mf.get("finding_name", ""),
                        "hpo": mf.get("hpo_term", ""),
                        "severity": mf.get("severity"),
                        "disease_hint": mf.get("disease_hint"),
                        "date": date,
                        "source": filename,
                    })
                    # Also add HPO terms
                    hpo = mf.get("hpo_term")
                    if hpo and hpo not in hpo_terms:
                        hpo_terms.append(hpo)

            elif doc_type == "pathology_report":
                # Pathology parser returns findings as {liver_copper: val, mallory_bodies: True, ...}
                for key, value in findings.items():
                    if isinstance(value, (int, float)) and value > 0:
                        finding_name = key
                        if key == "liver_copper" and value > 50:
                            finding_name = "liver_copper_elevated"
                        elif key == "liver_iron" and value > 0:
                            finding_name = "liver_iron_elevated"
                        pathology_findings.append({
                            "finding": finding_name,
                            "value": value,
                            "unit": "mcg/g dry weight" if "copper" in key or "iron" in key else "",
                            "date": date,
                            "source": filename,
                        })
                    elif isinstance(value, bool) and value:
                        pathology_findings.append({
                            "finding": key,
                            "value": True,
                            "date": date,
                            "source": filename,
                        })

            elif doc_type == "genetic_report":
                # Genetics parser returns findings as {variants: [...], genes_tested_negative: [...]}
                for variant in findings.get("variants", []):
                    genetic_findings.append(variant)

            elif doc_type == "clinical_notes":
                # Clinical notes parser returns findings as {hpo_terms: {hpo_id: desc}, 
                # previous_diagnoses: [...], symptoms: [...], ...}
                hpo_dict = findings.get("hpo_terms", {})
                if isinstance(hpo_dict, dict):
                    for hpo_id, desc in hpo_dict.items():
                        if hpo_id not in hpo_terms:
                            hpo_terms.append(hpo_id)
                        clinical_observations.append(str(desc))
                elif isinstance(hpo_dict, list):
                    for item in hpo_dict:
                        if isinstance(item, str) and item not in hpo_terms:
                            hpo_terms.append(item)

                prev_diag = findings.get("previous_diagnoses", [])
                previous_diagnoses.extend(prev_diag)

                symptoms = findings.get("symptoms", [])
                clinical_observations.extend(symptoms)

                # Also grab clinical_observations from the parser result directly
                obs = result.get("clinical_observations", [])
                clinical_observations.extend(obs)

            elif doc_type == "medication_history":
                # Medication parser returns findings as {disease_relevant_drugs: [...], other_medications: [...]}
                for drug_entry in findings.get("disease_relevant_drugs", []):
                    medication_evidence.append({
                        "drug": drug_entry.get("drug", ""),
                        "implied_disease": drug_entry.get("implied_disease", ""),
                        "orpha_code": drug_entry.get("orpha_code", ""),
                        "weight": 0.6,
                        "implies_diagnosis": drug_entry.get("implies_diagnosis", False),
                    })

        # Compute data quality
        expected_types = ["blood_report", "urine_report", "radiology_report",
                          "pathology_report", "genetic_report", "clinical_notes"]
        present_count = len([t for t in expected_types if t in doc_types_present])
        completeness_score = present_count / len(expected_types)

        missing_high_value_tests = []

        # Check for Wilson Disease specific missing tests
        ceruloplasmin_data = blood_markers.get("ceruloplasmin")
        serum_copper_data = blood_markers.get("serum_copper") or blood_markers.get("copper")
        
        ceruloplasmin_low = (ceruloplasmin_data and isinstance(ceruloplasmin_data, dict) and
                            ceruloplasmin_data.get("status") in ["LOW", "CRITICAL_LOW"])
        copper_high = (serum_copper_data and isinstance(serum_copper_data, dict) and
                       serum_copper_data.get("status") in ["HIGH", "CRITICAL_HIGH"])

        wilson_suspected = ceruloplasmin_low or copper_high

        if wilson_suspected and not any("urine_copper" in str(k) for k in urine_markers.keys()):
            missing_high_value_tests.append("24-hour urine copper not found")

        if not ceruloplasmin_data:
            missing_high_value_tests.append("Ceruloplasmin not tested in any report")

        if "genetic_report" not in doc_types_present:
            missing_high_value_tests.append("Genetic testing not performed")

        liver_enzymes_elevated = False
        for marker_name in ["alt", "ast"]:
            marker_data = blood_markers.get(marker_name)
            if marker_data and isinstance(marker_data, dict) and marker_data.get("status") in ["HIGH", "CRITICAL_HIGH"]:
                liver_enzymes_elevated = True

        if liver_enzymes_elevated and "pathology_report" not in doc_types_present:
            missing_high_value_tests.append("Liver biopsy not found - consider with copper/iron quantification")

        data_quality = {
            "completeness_score": round(completeness_score, 2),
            "missing_high_value_tests": missing_high_value_tests,
            "warnings": warnings
        }

        # Build document summary
        doc_type_counts = {}
        for r in unique_results:
            dt = r.get("document_type", "unknown")
            doc_type_counts[dt] = doc_type_counts.get(dt, 0) + 1

        return {
            "blood_markers": blood_markers,
            "urine_markers": urine_markers,
            "radiology_findings": radiology_findings,
            "pathology_findings": pathology_findings,
            "genetic_findings": genetic_findings,
            "clinical_observations": list(set(clinical_observations)),
            "hpo_terms": list(set(hpo_terms)),
            "medication_evidence": medication_evidence,
            "previous_diagnoses": previous_diagnoses,
            "data_quality": data_quality,
            "document_summary": {
                "total_documents": len(unique_results),
                "document_types": [f"{dt} x{count}" for dt, count in doc_type_counts.items()],
            }
        }
