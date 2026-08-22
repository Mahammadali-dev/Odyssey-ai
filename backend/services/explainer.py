"""
Generates human-readable explanations for diagnosis results.
"""

from typing import Dict, Any, List


class DiagnosisExplainer:
    def explain(self, disease_name: str, score: float, evidence: Dict[str, Any],
                data_quality: Dict[str, Any] = None) -> Dict[str, Any]:
        # Confidence label
        if score < 0.30:
            confidence_label = "Insufficient evidence"
        elif score < 0.50:
            confidence_label = "Weak pattern, further testing advised"
        elif score < 0.70:
            confidence_label = "Moderate pattern, clinical correlation needed"
        elif score < 0.85:
            confidence_label = "Strong pattern, specialist referral recommended"
        elif score < 0.97:
            confidence_label = "Very strong pattern, high clinical suspicion"
        else:
            confidence_label = "Genetically confirmed"

        summary = f"Analysis indicates a {confidence_label.lower()} for {disease_name} (Score: {score:.2f})."

        evidence_breakdown = []

        # Blood markers - handle both dict and list formats
        blood_markers = evidence.get("blood_markers", {})
        if isinstance(blood_markers, list):
            for item in blood_markers:
                if isinstance(item, dict):
                    marker = item.get("marker", "")
                    status = item.get("status", "")
                    value = item.get("value", "")
                    fold = item.get("fold_change")
                    fold_str = f"{fold:.1f}" if fold else "N/A"
                    above_below = "above" if status in ("HIGH", "CRITICAL_HIGH") else "below"
                    evidence_breakdown.append(
                        f"Blood test: {marker} is {status} at {value} ({fold_str}x {above_below} normal)"
                    )
        elif isinstance(blood_markers, dict):
            for marker, data in blood_markers.items():
                if isinstance(data, dict) and "status" in data:
                    fold = data.get("fold_change")
                    fold_str = f"{fold:.1f}" if fold else "N/A"
                    above_below = "above" if data.get("status") in ("HIGH", "CRITICAL_HIGH") else "below"
                    evidence_breakdown.append(
                        f"Blood test: {marker} is {data['status']} at {data.get('value')} ({fold_str}x {above_below} normal)"
                    )

        # Urine markers - handle both formats
        urine_markers = evidence.get("urine", evidence.get("urine_markers", {}))
        if isinstance(urine_markers, list):
            for item in urine_markers:
                if isinstance(item, dict):
                    evidence_breakdown.append(
                        f"Urine test: {item.get('marker', '')} {item.get('status', 'abnormal')}"
                    )
        elif isinstance(urine_markers, dict):
            for marker, data in urine_markers.items():
                status = data.get("status", "abnormal") if isinstance(data, dict) else "abnormal"
                evidence_breakdown.append(f"Urine test: {marker} {status}")

        # Radiology findings
        for finding in evidence.get("radiology", evidence.get("radiology_findings", [])):
            if isinstance(finding, dict):
                name = finding.get("finding", finding.get("finding_name", ""))
                date = finding.get("date", "Unknown date")
                hpo = finding.get("hpo", finding.get("hpo_term", ""))
                evidence_breakdown.append(f"Radiology: {name} noted on {date}")

        # Pathology findings
        for finding in evidence.get("pathology", evidence.get("pathology_findings", [])):
            if isinstance(finding, dict):
                name = finding.get("finding", "")
                value = finding.get("value", "")
                unit = finding.get("unit", "")
                if isinstance(value, bool):
                    evidence_breakdown.append(f"Pathology: {name} present")
                else:
                    evidence_breakdown.append(f"Pathology: {name} = {value} {unit}".strip())

        # Genetic findings
        for finding in evidence.get("genetic", evidence.get("genetic_findings", [])):
            if isinstance(finding, dict):
                gene = finding.get("gene", "Unknown")
                variant = finding.get("variant", "Unknown")
                classification = finding.get("classification", "Unknown")
                evidence_breakdown.append(f"Genetic: {gene} {variant} - {classification}")

        # Medications
        for med in evidence.get("medication", evidence.get("medication_evidence", [])):
            if isinstance(med, dict):
                drug = med.get("drug", med.get("medication", "Unknown"))
                indication = med.get("implied_disease", med.get("indication", ""))
                evidence_breakdown.append(f"Medication: Patient on {drug} ({indication})")

        # Clinical observations
        for obs in evidence.get("clinical", evidence.get("clinical_observations", [])):
            if isinstance(obs, dict):
                hpo = obs.get("hpo_term", "")
                evidence_breakdown.append(f"Clinical exam: HPO {hpo}")
            elif isinstance(obs, str):
                evidence_breakdown.append(f"Clinical exam: {obs}")

        # Trends
        for trend in evidence.get("trends", []):
            if isinstance(trend, dict):
                marker = trend.get("marker", "")
                direction = trend.get("direction", "")
                change = trend.get("change_percent", 0)
                evidence_breakdown.append(
                    f"Longitudinal trend: {marker} {direction} ({change:.1f}% change)"
                )

        # Contributing document types
        contributing_documents = [k for k, v in evidence.items()
                                  if v and k not in ("symptoms",)]

        # Missing tests
        missing_tests = []
        if data_quality:
            missing_tests = data_quality.get("missing_high_value_tests", [])

        # Action plan
        action_plan = []
        disease_lower = disease_name.lower()
        missing_str = " ".join(missing_tests).lower()

        if "genetic testing" in missing_str or "genetic" in missing_str:
            action_plan.append("Consider genetic testing for relevant genes")

        if "urine copper" in missing_str and "wilson" in disease_lower:
            action_plan.append("Perform 24-hour urine copper collection")

        if "liver biopsy" in missing_str and ("liver" in disease_lower or "wilson" in disease_lower or "hemochromatosis" in disease_lower):
            action_plan.append("Consider liver biopsy with copper/iron quantification")

        if "wilson" in disease_lower:
            action_plan.append("Request slit-lamp examination for Kayser-Fleischer rings")

        if "gaucher" in disease_lower:
            action_plan.append("Consider beta-glucocerebrosidase enzyme activity assay")

        if "fabry" in disease_lower:
            action_plan.append("Consider alpha-galactosidase A enzyme activity assay")

        action_plan.append("Consult a specialist in rare/metabolic diseases")
        action_plan.append("Bring all previous reports to specialist consultation")

        # Urgency
        urgency = "routine"
        has_critical = False

        # Check for critical values in blood markers
        if isinstance(blood_markers, list):
            has_critical = any(
                isinstance(d, dict) and d.get("status") in ("CRITICAL_HIGH", "CRITICAL_LOW")
                for d in blood_markers
            )
        elif isinstance(blood_markers, dict):
            has_critical = any(
                isinstance(d, dict) and d.get("status") in ("CRITICAL_HIGH", "CRITICAL_LOW")
                for d in blood_markers.values()
            )

        if has_critical:
            urgency = "emergency"
        elif score > 0.7:
            urgency = "urgent"
        elif score > 0.5:
            urgency = "soon"

        return {
            "summary": summary,
            "confidence_label": confidence_label,
            "evidence_breakdown": evidence_breakdown,
            "contributing_documents": contributing_documents,
            "missing_tests": missing_tests,
            "action_plan": action_plan,
            "urgency": urgency
        }
