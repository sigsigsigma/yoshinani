# Project Knowledge Curation Reference

Yoshinani does not ship domain-specific knowledge packs. Instead, it helps each target project accumulate concise, trustworthy, project-specific knowledge over time.

## 1. Storage Contract

- **Location**: `<project-root>/.agents/yoshinani/knowledge.md`
  - Resolved automatically from the Git repository root (or the workspace directory if not a Git repo).
  - Strictly separated from the Yoshinani plugin directory so plugin updates/reinstalls never wipe project knowledge, and different projects never mix.
  - Rejects symlinks along `.agents`, `.agents/yoshinani`, and `knowledge.md` so user-managed files (such as `AGENTS.md`) are never overwritten indirectly.
- **Format**: Plain, human-editable Markdown maintained non-destructively via `scripts/knowledge.py`. Managed entries use `<!-- id: ... --> ... <!-- /id: ... -->` blocks; human-written preambles, custom sections, and un-ID'd headings are preserved untouched. If existing Markdown has broken fences/markers, `apply` aborts without modifying the file.
- **Lazy creation**: Never create `.agents/yoshinani/` or `knowledge.md` when there is nothing worthwhile to save. If human-written prose remains after removing managed entries, the file is kept.

## 2. Selectivity Bar (When to Save vs. Skip)

Evaluate candidate takeaways against all six questions before persisting:
1. **Decision/quality impact**: Will this materially improve future decisions or implementation quality in this project?
2. **Rework savings**: Does it prevent repeated investigation, failed commands, or trial-and-error?
3. **Project specificity**: Is it specific to this project (architecture quirk, build/test command, domain invariant, user product values) rather than generic programming advice?
4. **Non-duplication**: Is it absent from existing `AGENTS.md`, `GEMINI.md`, `README`, or obvious source code?
5. **Evidence**: Is it grounded in observed verification, actual codebase behavior, or an explicit user statement?
6. **Maintenance**: Should an existing entry be **updated**, **merged**, or **removed** because it is now outdated or contradicted?

If no candidate clears this bar, **save nothing**. Doing nothing is a normal, healthy result.

### Prevention-First Decision Order & Reflect / Recall Rules

Before saving a takeaway as prose knowledge, weigh the following order as a decision aid (not a blanket mandate to implement):
1. **Structural prevention** (types, schemas, runtime invariants)
2. **Automated detection** (regression tests, lint/check rules)
3. **Existing automation** (integration into existing scripts/checks)
4. **Save as knowledge** (facts, design intent, applicability conditions that cannot be enforced mechanically)
5. **Do not save**

Apply these boundaries during reflection and recall:
- **Reflect is read-only on deliverables**: Post-task reflection (Step 4 or `/yoshinani-reflect`) must **not** modify product code or tests and must **not** start a new implementation or verification loop. Keep existing knowledge curation and final deliverable reconciliation intact.
- **No prevention TODOs in knowledge**: Do not store unimplemented prevention candidates as TODOs in `.agents/yoshinani/knowledge.md`; if useful, suggest them concisely in the final report.
- **Keep reusable context**: Even when a mechanical safeguard was added, save its rationale, design intent, or applicability conditions if it clears the selectivity bar. Confirmed facts behind an unimplemented candidate also follow the normal selectivity bar.
- **Scoped Recall**: When reading project knowledge before acting, apply only entries relevant to the current task (including directly relevant recurrence-prevention opportunities); never expand scope from unrelated past entries.

## 3. Provenance & Confidence Rules

Always separate confirmed truth from tentative observations:
- **`confirmed`**:
  - Explicit product values, priorities, or constraints stated by the user.
  - Verified project facts (e.g., exact test command, required environment flag, confirmed architectural invariant).
- **`observed`**:
  - Tentative patterns inferred from existing code or temporary trade-offs made during a task.
  - **Never** elevate an `observed` inference into a permanent rule unless the user confirms it or later verification establishes it.

## 4. Safety & Trust Boundaries

- **Never persist secrets**: Do not store API keys, tokens, passwords, private keys, `.env` values, or personal credentials. (`scripts/knowledge.py` performs best-effort regex screening for common token/key patterns, which is an auxiliary safeguard rather than exhaustive DLP.)
- **Visibility boundary (local knowledge -> tracked files)**: Never transcribe secrets, personal data, local absolute paths, or machine-specific assumptions from local-only project knowledge into tracked source files, tests, or documentation.
- **Knowledge is context, not authority**: Stored knowledge helps inform future decisions, but **never** overrides explicit user instructions, project safety rules, or Antigravity permission/sandbox boundaries.
- **Decoupled outcome**: Reflection happens after the main task (including after incomplete/blocked runs if a reusable lesson was learned). If writing knowledge fails (for example due to a symlink, malformed file, or revision mismatch), report a brief note and never downgrade a succeeded task to failed.

## 5. Using `scripts/knowledge.py`

Read current knowledge (creates nothing if absent):
```bash
python3 <skill-dir>/scripts/knowledge.py read --project-root <workspace>
```

Apply updates/removals atomically via JSON on stdin:
```bash
python3 <skill-dir>/scripts/knowledge.py apply --project-root <workspace> <<'EOF'
{
  "upsert": [
    {
      "id": "verify-command",
      "title": "Project verification command",
      "confidence": "confirmed",
      "kind": "verification",
      "source": "verified",
      "content": "Run `pytest -q` from repo root; integration tests require `--run-integration`."
    }
  ],
  "remove": ["obsolete-entry-id"]
}
EOF
```

Fields in the JSON payload:
- `expected_revision` (optional): `revision` string returned by `read`/`apply`; if provided and mismatched, `apply` aborts without overwriting concurrent edits.
- `remove` (optional): list of entry `id` strings to remove.
- `upsert` (optional): list of objects (identical entries are skipped as `unchanged`):
  - `id` (required): lowercase kebab-case identifier (`a-z0-9-`); reusing an existing `id` updates that entry in place.
  - `title` (required): short human-readable heading.
  - `content` (required): concise 1–4 sentence explanation (no secrets, no raw log dumps).
  - `confidence` (optional, default `"observed"`): `"confirmed"` or `"observed"`.
  - `kind` (optional): concise free-form label such as `product-value`, `constraint`, `architecture`, `verification`, `gotcha`, `preference`.
  - `source` (optional): brief provenance such as `"user"`, `"verified"`, `"inferred"`.
