---
name: yoshinani-reflect
description: >-
  Review the current or recent development task and selectively curate durable,
  project-specific knowledge into .agents/yoshinani/knowledge.md. Invoke
  explicitly with /yoshinani-reflect.
disable-model-invocation: true
---

# Yoshinani Reflect (`/yoshinani-reflect`)

Run a focused post-task reflection for the active project, following [knowledge-curation.md](../yoshinani/references/knowledge-curation.md).

## Steps
1. Read any existing project knowledge without creating files:
   ```bash
   python3 <this-skill-dir>/../yoshinani/scripts/knowledge.py read --project-root <workspace>
   ```
2. Review recent conversation work, diffs, test findings, and explicit user priorities.
3. Filter candidate insights strictly:
   - Keep only project-specific, evidence-backed insights that will improve future decisions or prevent rework and are not already documented in code, `AGENTS.md`, or `README`.
   - Separate `confirmed` (user-stated values/constraints or verified facts) from `observed` (tentative inferences or temporary trade-offs).
   - Identify any existing entries that should be updated, merged, or removed because they are stale.
   - Exclude all secrets, tokens, private paths, and generic advice.
4. If nothing is worth saving or updating, **do not create or touch any file** and report that no knowledge update was needed.
5. Otherwise, apply the changes via:
   ```bash
   python3 <this-skill-dir>/../yoshinani/scripts/knowledge.py apply --project-root <workspace>
   ```
   and report concisely what was added, updated, or pruned.
6. If persistence fails for any reason, report the error clearly without altering any other task outcome.
