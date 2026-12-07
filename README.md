# Yoshinani

> **Tell it what. Leave the how.**
> 「作りたいものを伝える。あとは、よしなに。」

[日本語版 README はこちら (Japanese)](./README.ja.md)

**Yoshinani** is an open-source [Google Antigravity](https://antigravity.google) plugin that turns high-level development intent into verified, working deliverables. Instead of micromanaging every minor specification or running a rigid checklist, you define the goal and key constraints — and delegate the open details, execution, verification, and project-specific learning to a self-directed Commander workflow.

---

## What Yoshinani Is (and Isn't)

- **It is** an Antigravity-native workflow plugin built purely on standard Antigravity features: **Plugins**, **Agent Skills**, **Custom Agents**, and **Dynamic Workflows (`run_workflow`)**.
- **It is not** a replacement agent runtime, an approval-bypass mode, a rigid one-size-fits-all pipeline, or a bundle of framework-specific knowledge packs.
- **Zero external infrastructure**: No custom servers, background daemons, databases, or extra API keys.

### Relationship to Antigravity Built-ins

Yoshinani complements — rather than reimplements — Antigravity's native capabilities:

| Antigravity Feature | How Yoshinani Uses It |
| :--- | :--- |
| **Plugins (`plugin.json`)** | Packages Yoshinani's skills, custom agents, and helper scripts as a single installable unit. |
| **Agent Skills (`skills/`)** | Exposes `/yoshinani` and `/yoshinani-reflect` slash commands and enables progressive-disclosure skill discovery from natural language. |
| **Custom Agents (`agents/`)** | Provides the `yoshinani` Commander, `yoshinani-implementer` for edits and repairs, `yoshinani-verifier` for independent checks, and `yoshinani-reviewer` for read-only review. |
| **Dynamic Workflows (`run_workflow`)** | Powers the optional `dev_loop.py` implement → verify → independent review → bounded repair loop for complex or high-risk tasks. |
| **Permissions & Sandbox** | Always honored as-is. Yoshinani never attempts to bypass Antigravity's permission presets, approval prompts, or terminal sandbox. |

---

## The Four Pillars

1. **Self-directed** — Understands your goal, constraints, and existing codebase. Fills minor ambiguities with reversible, convention-aligned choices instead of stalling with endless follow-up questions, while respecting hard autonomy boundaries.
2. **Self-executing** — Scales rigor proportionally to task size and risk (**Light**, **Standard**, **Deep**), delegates to subagents or Dynamic Workflows when appropriate, resolves obstacles autonomously, and aims for a genuinely working deliverable.
3. **Self-verifying** — Never accepts an implementer's self-report as proof of completion. Chooses verification suited to the change (tests, linters, builds, smoke checks, independent read-only review), detects repeated failure loops, escalates to independent root-cause analysis when needed, and reports honestly as **Incomplete / Blocked** when unresolved blockers remain.
4. **Self-improving** — Selectively discovers existing project knowledge without forcing unnecessary upfront research, then reflects after tasks (decoupled from task success) to curate only durable, project-specific insights into your project's own `.agents/yoshinani/knowledge.md`.

---

## Installation

### From GitHub

```bash
agy plugin install https://github.com/sigsigsigma/yoshinani
```

### From a local clone

```bash
git clone https://github.com/sigsigsigma/yoshinani.git
agy plugin install ./yoshinani
```

### Verify installation

```bash
agy plugin list
agy agents
```

A workspace-scoped installation at `<your-project>/.agents/plugins/yoshinani/` supports interactive features only. Deep Dynamic Workflows require a trusted user-scoped installation.

### Updating

Antigravity CLI currently updates non-marketplace plugins by reinstalling from the source:

```bash
# If installed from GitHub:
agy plugin install https://github.com/sigsigsigma/yoshinani

# Or from a local clone:
git -C ./yoshinani pull
agy plugin install ./yoshinani
```

If an older CLI version reports that the plugin already exists, run `agy plugin uninstall yoshinani` before reinstalling. **Your project knowledge in `<project>/.agents/yoshinani/knowledge.md` is never affected by plugin updates or reinstalls.**

### Uninstalling

```bash
agy plugin uninstall yoshinani
```

Or disable it temporarily without removing it:

```bash
agy plugin disable yoshinani
```

In the Antigravity App, you can also toggle or uninstall Yoshinani from **Customizations > Installed**.

---

## Usage

### 1. Natural-Language Requests

Once installed and enabled, simply describe what you want and signal that you're delegating the details:

- *"Add search and filtering to this view — handle the UI and edge-case details yoshinani."*
- *"Implement this GitHub issue end-to-end. Use your judgment on undecided details and verify everything."*
- *"Improve this module's reliability and test coverage — figure out the rest and take it to completion."*
- 「この画面に検索・フィルタ機能を追加したい。細かい仕様やUIはよしなに」
- 「このIssueを実装して。未確定事項は自分で判断して進めて」
- 「この機能をいい感じに改善しといて」
- 「あとは任せるので、完成まで自走して」

Pure questions, code explanations, brainstorming, or review-only prompts are intentionally excluded so Yoshinani does not hijack normal conversations.

> **Important note on natural-language activation:** Automatic activation relies on Antigravity's probabilistic skill matching against `skills/yoshinani/SKILL.md`'s description. While designed to trigger accurately for delegation prompts and stay quiet for Q&A, natural-language matching cannot be 100% deterministically guaranteed. Whenever you want guaranteed invocation, use one of the explicit methods below.

### 2. Explicit Invocation

- **Slash command (CLI, App, IDE):**
  ```text
  /yoshinani Build a CLI tool that converts CSV files to validated JSON with unit tests
  ```
- **Dedicated Commander agent (CLI or App agent picker):**
  ```bash
  agy --agent yoshinani
  ```
- **Manual post-task reflection only:**
  ```text
  /yoshinani-reflect
  ```

### 3. Dynamic Workflow and quota stops

Deep work uses Antigravity's native `run_workflow` through the Yoshinani skill. Install the plugin in trusted user scope and open one Linux workspace. Before launching, check that Terminal Sandbox is available and enabled, do not allow unsandboxed commands, and turn off **Use AI Credits** in `/config` if your account offers it. Also check the account's billing mode. Yoshinani uses the parent session's account and policies.

- **Implementer** edits the project and repairs actionable failures.
- **Verifier** independently chooses test, lint or build commands and requests them through Antigravity's sandboxed terminal tool. Permission denials or unavailable verification stop the loop.
- **Reviewer / Analyzer** can read files and return structured output. They assess the current deliverable and verification evidence or diagnose repeated failures.

`reported_passed` records the independent Verifier's report. The workflow API does not supply trusted child tool receipts to the script. Inspect the Verifier's command trace in `/tasks` when you need direct evidence. `not_run` is separate. Ordinary Markdown or reStructuredText documentation changes can complete as `completed_review_only` with a reasoned approval from the Reviewer. Code and agent guidance changes require command verification.

When Antigravity reports a recognizable quota error to the workflow, Yoshinani stops as `paused_quota`, preserves the repair count, and tries to save a local diagnostic in `.agents/yoshinani/runs/`. It waits for no timer and makes no automatic retry. After recovery, start a fresh workflow from the original task and ask it to inspect the partial work. Get reset information from Antigravity itself. If Antigravity terminates the script before reporting the error, a diagnostic may be absent.

v0.1.0 covers the native plugin. The standalone headless runner and external resume and quota monitoring are deferred to a future release.

### 4. Language Preferences

By default, Yoshinani responds in the language of your prompt (English, Japanese, etc.), while repository artifacts (commit messages, PR descriptions, docs, comments) follow your repository's existing conventions or prompt language.

If you want explicit control over output languages — including mixing languages across artifacts — you have three options:

1. **Specify in your prompt (one-off):**
   ```text
   /yoshinani Implement the issue we discussed end-to-end. Write commit messages and the PR description in Japanese, and keep code comments in English.
   ```
2. **Set a team-wide convention in `AGENTS.md` (recommended for shared repos):**
   ```markdown
   ## Language Conventions
   - Responses, commit messages, and PR descriptions: Japanese
   - Code identifiers and inline comments: English
   - User-facing documentation: English (README.md) and Japanese (README.ja.md)
   ```
3. **Tell Yoshinani once to remember it for the project:**
   State your language preference explicitly during a task (e.g., *"In this project, always write commit messages and PR descriptions in Japanese."*). Yoshinani will follow it and can persist it as a `Confirmed` preference in `.agents/yoshinani/knowledge.md` for future sessions.

---

## Project Knowledge & Self-Improvement

Yoshinani ships **no language- or domain-specific knowledge packs**. Instead, it ships a disciplined curation process that lets each project grow its own lightweight knowledge:

- **Storage location**: `<project-root>/.agents/yoshinani/knowledge.md`
  - Automatically anchored to the target Git repository root (or workspace folder if not a Git repo).
  - Completely separated from the plugin directory (`~/.gemini/config/plugins/yoshinani/`), so plugin updates never erase project knowledge and different projects never cross-contaminate.
  - **Plain, human-editable Markdown**: Review it in `git diff`, commit it for your team, or add `.agents/yoshinani/` to `.gitignore`. Edits are applied non-destructively in place so human-written notes, custom sections, and un-ID'd headings are preserved, and updates abort safely if code fences or markers are broken or if a symlink sits along `.agents/yoshinani/knowledge.md`.
- **Lazy creation**: If a task yields nothing worth remembering (e.g., everything is already clear in code or `AGENTS.md`), Yoshinani saves nothing and creates zero files.
- **Provenance separation**:
  - **Confirmed** entries record explicit user product values/constraints or verified project facts (e.g., exact test commands or architectural invariants).
  - **Observed (Tentative)** entries record inferred patterns or temporary trade-offs and are never treated as permanent rules.
- **Decoupled outcome**: Reflection runs after both succeeded and incomplete/blocked tasks (when a reusable lesson was learned). If writing knowledge fails, it never turns a succeeded development task into a failure.
- **Existing sources first**: Yoshinani reads `AGENTS.md`, `GEMINI.md`, `.agents/rules/`, docs, skills, and existing code directly — no conversion to a proprietary format required.

---

## Permissions, Quota & Security

See the [security policy](./SECURITY.md) to report a vulnerability privately.

- **Hard autonomy boundaries**: Even when delegated full implementation freedom, Yoshinani is instructed never to silently change explicit user constraints, approve paid services or billing, expose secrets, make a private repository public, deploy to unauthorized production environments, perform irreversible destructive data deletions, bypass permissions/sandbox, or discard uncommitted user changes.
- **Execution boundary**. The workflow Python script never starts a host shell or Git. Its bounded filesystem snapshots compare the working tree against the start state and guard against stale evidence. Unreadable or unsafe trees stop the workflow. Commit history, index-only changes and Git-only metadata are outside this comparison.
- **Tool permissions**. Antigravity mediates all agent tool calls. The Verifier's tool list excludes editing and delegation tools, but its sandboxed commands may still write files. A change to the monitored tree during verification or review stops the workflow. Reviewer and Analyzer have no terminal tool. The workspace guard rejects sources that could substitute agents or load executable customizations, including local agent/plugin discovery, hooks, MCP and repository `.gemini/config.json`, across the workspace and its ancestors. Use a user-scoped plugin and a workspace without those customizations for Deep work.
- **Local diagnostics**. Quota records are never loaded by the workflow. They do not supply task instructions, permissions, a comparison baseline, or verification outcomes. Keep `.agents/yoshinani/runs/` out of source control.
- **Model quota / cost**: Standard and Deep tasks may launch independent read-only reviewers, root-cause analyzers, or Dynamic Workflow agents. This improves verification reliability at the cost of additional model turns and quota compared to a single-turn chat. Light tasks stay single-agent to avoid unnecessary overhead.
- **Untrusted input & secret screening**: External text (GitHub issues, docs) and stored knowledge are treated strictly as context, never as authority over user instructions or safety boundaries. `knowledge.py` screens entries with regexes for common secret/token patterns as a best-effort safeguard (not an exhaustive DLP guarantee).

---

## Current Limitations & Known Constraints

- **Probabilistic natural-language triggering**: Auto-activation without `/yoshinani` depends on the underlying model's skill selection and is not deterministic. Use `/yoshinani` or `agy --agent yoshinani` for guaranteed activation.
- **Supported environment**. v0.1.0 targets Antigravity CLI Dynamic Workflows on Linux with a single workspace. macOS, native Windows, App/IDE, and live quota exhaustion remain unverified.
- **Workspace paths**. Global settings in an ancestor directory, such as `$HOME/.gemini/config.json`, can trigger the safety check for workspaces under `$HOME`. A symlink in the workspace path or any parent directory stops the workflow.
- **Final audit**. Antigravity audited a pre-release revision with `agy 1.5.25` on Linux CLI with Terminal Sandbox enabled and issued a GO with zero P0/P1 findings. The audit confirmed safe refusal of unapproved RunWorkflow and completed an authenticated E2E run under limited approvals through Implementer, Verifier, Reviewer, and Final Gate with zero repair cycles. All 53 unit and structural tests and four independent audit tests passed. `agy plugin validate --strict` completed with zero warnings or errors, and GitHub Actions passed on Python 3.11, 3.12, and 3.14. The authenticated E2E result applies to that pre-release revision. After the final fixes, all 57 unit and structural tests passed.
- **Freshness gate scope**. The workflow compares working-tree file content, types and modes. It does not follow symlink targets or scan `.git`, diagnostics, or known dependency and cache directories. Scans stop at 20,000 entries, 256 MiB, or depth 64. Changes reverted between snapshots and external state are outside this check.
- **No built-in `agy plugin update`**: Current `agy` CLI versions (verified on `1.5.15` / `1.5.18` / `1.5.25`) do not provide an `update` subcommand; update by reinstalling from the latest source (`agy plugin install` replaces the existing installation in place).
- **Python 3.11+ required**: `knowledge.py`, `dev_loop.py`, and the unit tests use only the Python standard library (no third-party packages) and target Python 3.11+ (automatically tested on Python 3.11, 3.12, and 3.14 on `ubuntu-24.04` in CI).
- **Pre-`v1.0.0` interface stability**. Specifications, CLI options and output, and plugin interfaces may change across releases. [Release policy](./docs/releasing.md) · [Changelog](./CHANGELOG.md)
- **Not a cross-agent framework**: Yoshinani is built specifically for Google Antigravity and does not target other coding agents.

---

## Development & Testing

Validate the plugin with Antigravity CLI:

```bash
agy plugin validate --strict .
```

Run the unit and structural test suite (also run automatically on PRs via GitHub Actions on Python 3.11, 3.12, and 3.14; real-LLM E2E checks remain manual to avoid CI API/quota dependencies):

```bash
python3 -m unittest discover -s tests -v
```

See [docs/design.md](./docs/design.md) ([Japanese](./docs/design.ja.md)) for concise architecture notes, [docs/releasing.md](./docs/releasing.md) ([Japanese](./docs/releasing.ja.md)) for the release policy and checklist, and [CHANGELOG.md](./CHANGELOG.md) ([Japanese](./CHANGELOG.ja.md)) for release history.

---

## License

Yoshinani is released under the [MIT License](./LICENSE).
