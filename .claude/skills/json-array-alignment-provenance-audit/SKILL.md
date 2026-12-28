---
name: json-array-alignment-provenance-audit
description: Audit explicit zero-based lineage claims from stable record IDs in an original JSON array to their new array positions; detect contradictory indices, duplicate assignments, and missing identities. Not payload semantics, schema compatibility, or file-diff analysis.
---

# JSON array alignment provenance audit

Use when a transformation declares an original-to-new position mapping for stable record IDs.

1. Obtain explicitly authorized local arrays of IDs and declared alignment claims. Do not repair, infer, or manufacture a missing claim. Project records to IDs only when their stable key is explicitly identified and unique on each side.
2. Read [schema](references/schema.md). Use the bounded, read-only CLI from this skill's directory: `python3 scripts/audit.py INPUT.json`.
3. Interpret status PASS as agreement between the declared mapping and the supplied IDs/positions. FAIL means one or more contradictions; report them before review findings. REVIEW identifies unknown/missing identities or omitted claims and needs human review. INVALID means the evidence could not be admitted.
4. Do not infer payload semantics, equivalence, source authenticity, or completeness beyond the supplied lists. Do not reorder, mutate, upload, or publish evidence through this skill.
