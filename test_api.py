"""Quick API endpoint test."""
import httpx
import json
import os

BASE = "http://localhost:8000"

# Test health
r = httpx.get(f"{BASE}/health")
print(f"Health: {r.json()}")

# Test diseases
r = httpx.get(f"{BASE}/api/diseases/")
data = r.json()
print(f"Diseases: {data['total']} diseases loaded")

# Test single report upload
test_file = "test_blood_api.txt"
with open(test_file, "w") as f:
    f.write("""Date: 01/09/2021
Hemoglobin: 9.8 g/dL
ALT: 145 U/L
AST: 128 U/L
Ceruloplasmin: 8 mg/dL
Serum Copper: 172 mcg/dL
Bilirubin Total: 2.8 mg/dL
""")

with open(test_file, "rb") as f:
    r = httpx.post(
        f"{BASE}/api/analyze/single",
        files={"file": ("blood_report.txt", f, "text/plain")},
        data={"age": "28", "sex": "female", "symptoms": "tremor,jaundice"},
        timeout=30.0,
    )

result = r.json()
print(f"Single report status: {result.get('status')}")
if result.get("diagnosis_results"):
    top = result["diagnosis_results"][0]
    print(f"Top diagnosis: {top['disease']} (score: {top['score']}) - {top['confidence_label']}")
    print(f"Evidence: {len(top.get('evidence', {}).get('blood_markers', []))} blood markers")
else:
    print("No diagnosis results")
    print(f"Response: {json.dumps(result, indent=2)[:500]}")

os.remove(test_file)
print("\nAPI test complete!")
