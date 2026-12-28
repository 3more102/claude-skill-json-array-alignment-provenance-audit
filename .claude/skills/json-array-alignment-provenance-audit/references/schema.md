# Input and output contract

Input is one UTF-8 JSON object with exactly `original`, `new`, `alignment`. Original and new are arrays of stable string IDs in their actual order. A key matches ASCII `[A-Za-z0-9._:-]{1,128}`, is case-sensitive, and must be unique within each source array. IDs may be repeated across arrays. This deliberately restricted format does not admit arbitrary Unicode or payload objects.

Alignment consists of objects with exactly `id` (explicit original ID) and `new_index` (zero-based signed JSON integer or null). An index must exist in new and its ID must literally match the claim. Null denotes a claim that the original ID is absent (if it is present, FAIL). No alignment order is assumed.

```json
{"original":["a","b"],"new":["b","a"],"alignment":[{"id":"a","new_index":1},{"id":"b","new_index":0}]}
```

- FAIL contradictions: repeated claim ID, repeated nonnull claimed index, index negative/out-of-range, index points at another ID, or a known original claims null despite presence.
- REVIEW evidence gaps when no contradiction: claim ID unknown to original, original absent from new, unmatched new-only ID, or missing original claim. A matching null on an absent original still produces REVIEW (absence is established within the supplied array; reason for loss is unknown). Unknown claims are never promoted into original provenance. For unknown IDs, concrete indices are still checked for range and target identity. A null for an unknown original is REVIEW, not invented provenance.
- PASS: no contradictions or gaps; all original and new IDs match one-to-one and all claims agree. Empty arrays and empty alignment are valid and vacuously PASS.
- INVALID: malformed input, extra/missing object keys, duplicate JSON keys, duplicate source IDs, invalid IDs, bool/float/exponent/nonfinite where integer required, invalid UTF-8, or admission failure. Input structural errors take precedence over audit verdict.

Limits: 1,000,000 input bytes; 10,000 IDs per side; 20,000 claims; integer lexemes ≤10 digits excluding optional minus. Only stable regular files on POSIX with a nonblocking, final-component nofollow open. Final symlinks, directories, special files and observed read-time changes rejected. The caller must admit parent directories; this is not a path sandbox nor proof against hostile concurrent rewrites.

CLI prints one JSON object and exits PASS=0, FAIL=1, REVIEW=2, INVALID=3. `correct_present_count` counts distinct known IDs with a correct nonnull index even if some other claim contradicts it. Contradiction records reference zero-based claim positions; reviews are sorted by ID and reason. Duplicate unknown claims may generate repeated reviews while still failing. Output may contain input IDs; treat it as sensitively as the admitted input.
