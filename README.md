# JSON array alignment provenance audit

Claude Code project skill for read-only verification of declared stable-ID position mappings after JSON array reordering. Distinguishes confirmed contradictions from evidence gaps; does not compare payloads, infer mappings, or alter data.

## Reproduce

After publication, clone the repository and change into its directory:

```sh
git clone https://github.com/3more102/claude-skill-json-array-alignment-provenance-audit.git
cd claude-skill-json-array-alignment-provenance-audit
python3 .claude/skills/json-array-alignment-provenance-audit/scripts/audit.py examples/pass.json
python3 .claude/skills/json-array-alignment-provenance-audit/scripts/audit.py examples/review.json
python3 .claude/skills/json-array-alignment-provenance-audit/scripts/audit.py examples/fail.json
python3 -m unittest discover -s tests -v
```

Requires POSIX and Python 3.9+ standard library. Review script and instructions before execution. For native Claude Code discovery in this checkout, start Claude Code in the project and invoke `/json-array-alignment-provenance-audit`. See [official Claude Code skill documentation](https://code.claude.com/docs/en/skills).

For an authorized separate project, change TARGET_PROJECT to its existing path, then run from this checkout:

```sh
target="TARGET_PROJECT"
src=".claude/skills/json-array-alignment-provenance-audit"
dest="$target/.claude/skills/json-array-alignment-provenance-audit"
test -d "$target" && test ! -e "$dest" && test ! -L "$dest" && mkdir -p "$target/.claude/skills" && mkdir "$dest" && cp -r "$src/SKILL.md" "$src/references" "$src/scripts" "$dest/"
```

Do not overwrite any existing skill. Parent folders must be within the authorized project. No automatic install or remote write occurs. CLI and frontmatter tests are offline; actual live Claude Code agent invocation is not tested. Example IDs are synthetic. Consult [schema](.claude/skills/json-array-alignment-provenance-audit/references/schema.md) for precise PASS, FAIL, REVIEW, INVALID semantics.

## Verification

26 native test methods, including 192 seeded CLI checks, plus 240 independent synthetic cases each tested twice. The independent oracle checks exact known IDs and claim-count/reason semantics. Reproduce:

```sh
python3 evidence/independent_oracle.py .claude/skills/json-array-alignment-provenance-audit/scripts/audit.py
```
