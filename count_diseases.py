import json
import os

data_dir = os.path.join("backend", "data")
files = ["kb_metabolic.json", "kb_hematology.json", "kb_neuro.json", 
         "kb_connective.json", "kb_syndromes.json"]
total = 0
for f in files:
    path = os.path.join(data_dir, f)
    if os.path.exists(path):
        data = json.load(open(path))
        count = len(data)
        total += count
        print(f"{f}: {count} diseases")
    else:
        print(f"{f}: NOT YET WRITTEN")

# Also check genetic variants
gv_path = os.path.join(data_dir, "genetic_variants_expanded.json")
if os.path.exists(gv_path):
    gv = json.load(open(gv_path))
    print(f"genetic_variants_expanded.json: {len(gv)} genes")
else:
    print("genetic_variants_expanded.json: NOT YET WRITTEN")

# Original disease_kb.json
orig = os.path.join(data_dir, "disease_kb.json")
if os.path.exists(orig):
    orig_data = json.load(open(orig))
    print(f"disease_kb.json (original): {len(orig_data)} diseases")
    total += len(orig_data)

print(f"\nTOTAL DISEASES: {total}")
