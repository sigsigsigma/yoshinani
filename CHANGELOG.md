# Changelog

[日本語版はこちら (Japanese)](./CHANGELOG.ja.md)

All notable changes to **Yoshinani** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html). See [docs/releasing.md](./docs/releasing.md) ([日本語](./docs/releasing.ja.md)) for the release policy and preparation workflow.

## [Unreleased]

## [0.1.0] - 2026-12-07

Initial release of Yoshinani.

### Added

- **Antigravity Plugin Bundle**: Root `plugin.json` manifest (`v0.1.0`, `license: "MIT"`), `assets/logo.svg`, and MIT `LICENSE`.
- **Agent Skills (`skills/`)**:
  - `/yoshinani` (`skills/yoshinani/SKILL.md` and `references/`): Bilingual Japanese/English delegation triggers with Q&A/brainstorming/review-only non-trigger guardrails, Light / Standard / Deep scaling, per-artifact language preference support, hard autonomy boundaries, and post-task reflection workflow.
  - `/yoshinani-reflect` (`skills/yoshinani-reflect/SKILL.md`): Explicit post-task knowledge curation skill (`disable-model-invocation: true`).
- **Custom Agents (`agents/`)**:
  - `yoshinani` (`agy --agent yoshinani`): Primary Commander agent with an explicit `tools:` allowlist.
  - `yoshinani-implementer`: Sandboxed subagent for Dynamic Workflow implementation and repair.
  - `yoshinani-verifier` runs independent checks through Antigravity's terminal sandbox. `yoshinani-reviewer` performs read-only review and root-cause analysis.
- **Dynamic Workflow**. Implements, verifies, reviews and repairs work with bounded attempts and working-tree freshness checks. Verification records distinguish an independent report from a skipped check.
- **Quota stops**. A recognized model quota error stops the workflow and preserves the repair budget. It can save diagnostics locally. Billing follows the parent session. A standalone headless runner, external monitoring, and cross-process restart are deferred.
- **Project-Scoped Knowledge Curation (`skills/yoshinani/scripts/knowledge.py`)**:
  - Lazy creation of `<project-root>/.agents/yoshinani/knowledge.md` separated from the plugin directory, non-destructive in-place block updates preserving human-written notes, `Confirmed` vs `Observed (Tentative)` provenance separation, symlink and plugin-directory boundary rejection, broken-fence abort, optimistic `expected_revision` conflict detection, and best-effort regex secret screening.
- **Documentation, Tests & CI**:
  - Bilingual documentation (`README.md`, `README.ja.md`, `docs/design.md`, `docs/design.ja.md`, `docs/releasing.md`, `docs/releasing.ja.md`, `CHANGELOG.md`, `CHANGELOG.ja.md`) and workspace contributor rules (`.agents/rules/AGENTS.md`).
  - Python 3.11+ standard-library `unittest` suite (`tests/`) and GitHub Actions CI (`.github/workflows/ci.yml` on `ubuntu-24.04` across Python `3.11`, `3.12`, and `3.14`).

[Unreleased]: https://github.com/sigsigsigma/yoshinani/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/sigsigsigma/yoshinani/releases/tag/v0.1.0
