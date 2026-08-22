"""
Merge all disease KB partial files into the main disease_kb.json
and merge genetic variants into genetic_variants.json.
"""
import json
import os

data_dir = os.path.join("backend", "data")

# Merge disease KBs
partial_files = [
    "disease_kb.json",        # original 11
    "kb_metabolic.json",      # 110
    "kb_hematology.json",     # 100
    "kb_neuro.json",          # 99
    "kb_connective.json",     # 100
    "kb_syndromes.json",      # 100
]

merged = {}
for f in partial_files:
    path = os.path.join(data_dir, f)
    if os.path.exists(path):
        data = json.load(open(path, encoding="utf-8"))
        before = len(merged)
        merged.update(data)
        added = len(merged) - before
        print(f"  {f}: {len(data)} entries, {added} new (after dedup)")

print(f"\nTotal merged diseases: {len(merged)}")

# Write merged disease_kb.json
output_path = os.path.join(data_dir, "disease_kb.json")
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(merged, f, indent=2, ensure_ascii=False)
print(f"Written to {output_path} ({os.path.getsize(output_path):,} bytes)")

# Merge genetic variants
gv_files = [
    "genetic_variants.json",          # original 11 genes
    "genetic_variants_expanded.json", # 337 genes
]

merged_gv = {}
for f in gv_files:
    path = os.path.join(data_dir, f)
    if os.path.exists(path):
        data = json.load(open(path, encoding="utf-8"))
        before = len(merged_gv)
        merged_gv.update(data)
        added = len(merged_gv) - before
        print(f"  {f}: {len(data)} entries, {added} new (after dedup)")

print(f"\nTotal merged genes: {len(merged_gv)}")

gv_output = os.path.join(data_dir, "genetic_variants.json")
with open(gv_output, "w", encoding="utf-8") as f:
    json.dump(merged_gv, f, indent=2, ensure_ascii=False)
print(f"Written to {gv_output} ({os.path.getsize(gv_output):,} bytes)")

# Validate: check every disease has required keys
errors = 0
for name, info in merged.items():
    if "orpha_code" not in info:
        print(f"  WARNING: {name} missing orpha_code")
        errors += 1
    if "description" not in info:
        print(f"  WARNING: {name} missing description")
        errors += 1
    if "marker_patterns" not in info:
        print(f"  WARNING: {name} missing marker_patterns")
        errors += 1

if errors == 0:
    print("\nAll entries valid!")
else:
    print(f"\n{errors} validation warnings")

print("\nDone!")
