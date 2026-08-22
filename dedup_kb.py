"""
Deduplicate disease_kb.json: merge entries that differ only in case.
Keep the entry with more marker_patterns or HPO terms.
"""
import json
import os

path = os.path.join("backend", "data", "disease_kb.json")
data = json.load(open(path, encoding="utf-8"))

# Find duplicates (case-insensitive)
seen = {}
dupes = []
for name in list(data.keys()):
    lower = name.lower()
    if lower in seen:
        dupes.append((seen[lower], name))
    else:
        seen[lower] = name

print(f"Found {len(dupes)} duplicate pairs:")
for orig, dup in dupes:
    orig_markers = len(data[orig].get("marker_patterns", {}))
    dup_markers = len(data[dup].get("marker_patterns", {}))
    orig_hpo = len(data[orig].get("hpo_terms", []))
    dup_hpo = len(data[dup].get("hpo_terms", []))
    print(f"  '{orig}' ({orig_markers} markers, {orig_hpo} HPO) vs '{dup}' ({dup_markers} markers, {dup_hpo} HPO)")
    
    # Keep the one with more data, remove the other
    if dup_markers + dup_hpo > orig_markers + orig_hpo:
        # The duplicate has more data — keep it under the original name
        data[orig] = data[dup]
        print(f"    -> Keeping '{dup}' data under '{orig}' name")
    else:
        print(f"    -> Keeping '{orig}'")
    del data[dup]

print(f"\nAfter dedup: {len(data)} diseases")

with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2, ensure_ascii=False)
print(f"Written to {path}")
