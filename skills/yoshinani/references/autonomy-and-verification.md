# Autonomy, Scaling, and Verification Reference

Read this reference when deciding execution depth, structuring verification, or handling stubborn failures.

## 1. Scaling Rigor to Risk

Avoid running the same heavy pipeline on every task. Pick the lightest tier that safely achieves the user's goal:

| Tier | Signals | Recommended Flow |
| :--- | :--- | :--- |
| **Light** | Clear scope, 1–2 files, low regression risk (e.g., typo, small utility tweak, focused doc update) | Direct edit -> targeted check -> brief reflection check. Skip `dev_loop.py` and independent review unless a subtle risk appears. |
| **Standard** | Multi-file feature, bug fix, GitHub Issue, new module, moderate ambiguity or regression risk | Selective discovery -> concise decision log -> implement -> run automated tests/lint/build/smoke checks -> independent read-only review for non-trivial logic -> bounded fixes -> reflect. |
| **Deep** | Greenfield app/subsystem, vague product prompt ("build X yoshinani"), cross-cutting refactor, high risk | Selective discovery -> explicit assumptions & plan -> `run_workflow` with `scripts/dev_loop.py` (persistent Implementer + independent sandboxed Verifier + fresh read-only Reviewer + on-demand Root-Cause Analyzer) -> final evidence audit -> reflect. |

You may upgrade mid-task (e.g., Light -> Standard) if you uncover hidden complexity or unexpected test failures.

## 2. Making Good Autonomous Decisions

When specifications are incomplete:
1. **Align with project truth first**: Check existing code, `AGENTS.md`, specs, tests, and `.agents/yoshinani/knowledge.md`.
2. **Optimize for the user's stated product goal**: Choose UX, architecture, and defaults that serve the end user rather than taking lazy shortcuts.
3. **Prefer reversible, standard choices**: Avoid lock-in, unnecessary dependencies, or speculative abstractions.
4. **Keep a concise decision log**: Note each non-obvious call and its rationale so the user can easily review or steer it later.
5. **Re-plan when reality pushes back**: If an assumption breaks during implementation or testing, update the plan instead of forcing a broken design.

## 3. Selecting Verification Methods

Choose checks that actually prove the deliverable works for the change made:
- **Code changes**: Unit/integration tests, type checks, linters, build/compilation.
- **CLI / scripts**: Real command execution on representative inputs + edge cases.
- **Web / UI apps**: Build check + real browser or rendered-output check when tools are available (e.g., `/browser` or headless smoke test).
- **Plugins / configs / docs**: Schema/CLI validators (e.g., `agy plugin validate`), link/path sanity checks, dry runs.
- **Non-trivial or risky changes**: Independent read-only review in a fresh context so the implementer's blind spots don't pass unchecked.

For Deep work, `reported_passed` is a structured report from an independent Verifier. Check the Antigravity task trace when command-level evidence is needed. Keep permissions and receipts visible, and stop when the sandbox is unavailable or a required action is denied. A Reviewer can approve work with `not_run` only when commands are genuinely unnecessary and the report gives a rationale.

### What Counts as Blocking in Independent Review
- **Blocking**: Correctness bugs, broken requirements, security/secret leaks, data corruption/loss risks, regressions, missing or weakened verification, and unsolicited recurrence-prevention changes that violate scope boundaries (e.g., unauthorized dependency/CI/plugin edits, broken public interfaces, uninvoked standalone scripts, or local-only paths/secrets transcribed into tracked files).
- **Non-blocking**: Pure style preferences, subjective naming debates, speculative future-proofing, minor polish ideas, and minor over-abstraction that does not break requirements or introduce fragility (record as optional notes, do not stall completion; escalate to blocking if over-abstraction causes scope creep, broken behavior, or weakened tests).

## 4. Breaking Out of Failure Loops

When verification or review fails:
1. **First occurrence**: Diagnose the concrete error/finding, fix the root cause (never suppress/skip tests), and re-verify. Fixes may be code edits or non-code adjustments (dependencies, caches, environment setup, or verification commands).
2. **Same failure recurs**: Stop iterating blindly. Spawn a fresh read-only **Root-Cause Analyzer** (or step back completely) to ask:
   - Why did the previous fix fail?
   - Is this an implementation bug, a wrong assumption, a test/fixture issue, or an environment/external constraint?
   - What genuinely different strategy is needed?
3. **Unfixable blocker / still failing after analysis / budget exhausted**: Halt cleanly and report **Incomplete / Blocked** with:
   - Exact failing checks or blocking findings
   - What was tried and why it did not resolve the issue
   - What already works and is preserved
   - Concrete next step or input needed from the user
4. **Model quota exhaustion**. Stop as `paused_quota` when Antigravity reports exhaustion. Save a diagnostic when possible and leave the interrupted repair uncounted. After recovery, start a fresh workflow from the original task. Disable Use AI Credits in the parent session when available and verify the account billing mode.

## 5. Recurrence Prevention (Encode & Enforce)

During implementation or repair, when you encounter a concrete recurrence risk (such as a boundary bug, state invariant mismatch, or missing check), consider whether to prevent it mechanically rather than relying only on prose notes:
- **Encode**: Integrate a low-cost, low-risk safeguard into an existing project mechanism (e.g., regression test, type or runtime constraint, existing lint/check, shared helper).
- **Enforce**: Ensure the safeguard actually runs in the project's existing execution path or verification commands — do not leave uninvoked standalone scripts.
- **Optional by design**: Recurrence prevention is never a mandatory deliverable. If no clear opportunity exists (e.g., copy edits or transient environment errors), add nothing.

### Boundaries for Unsolicited Prevention Changes

These boundaries govern **unsolicited** recurrence-prevention additions only; they never restrict explicitly requested task work:
1. **Direct causality and low risk**: Limit additions to changes directly tied to the current task and integrated into existing mechanisms. New test files that follow project conventions are allowed; do not apply an arbitrary file-count cap.
2. **No unauthorized expansion**: Never autonomously add external dependencies or toolchains, modify CI/permission/plugin configurations without permission, break public interfaces (including narrowing accepted inputs or adding unrequested exceptions without documented or requested basis), or make unrelated refactors. If a larger improvement is worthwhile, propose it concisely in the final report instead.
3. **Evidence over speculation**: Never codify transient environment failures or weak hypotheses into permanent constraints. When in doubt, do not add extra changes.
4. **Preserve safety and visibility boundaries**: Respect uncommitted user changes, approvals, permissions, secrets, and knowledge visibility. Never transcribe personal data, secrets, local absolute paths, or machine-specific assumptions from local-only knowledge into tracked project files.
5. **Standard verification only**: Verify and repair any added safeguard through the normal verification and review flow. Never treat unverified prevention changes as passing, and never introduce a separate repair loop or unsafe auto-rollback.

### Tier Alignment
- **Light**: Allow only localized prevention that requires no extra orchestration (e.g., a targeted regression test or guard in the touched area).
- **Standard & Deep**: Apply the same Encode & Enforce judgment during implementation and repair within existing phases and repair budgets.
