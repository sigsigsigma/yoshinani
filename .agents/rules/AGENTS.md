# Yoshinani Repository Agent Instructions

This rule file applies only when working inside the `yoshinani` repository workspace. It is intentionally located at `.agents/rules/AGENTS.md` — not at the repository root `AGENTS.md` (which triggers an `agy plugin validate --strict` warning) and not under `rules/AGENTS.md` (which would inject contributor rules into end users' sessions when Yoshinani is installed as a plugin).

## Key Reference Documents

- **Architecture & platform constraints**: [docs/design.md](../../docs/design.md) ([日本語](../../docs/design.ja.md))
- **Release policy, pre-publication audit & tagging workflow**: [docs/releasing.md](../../docs/releasing.md) ([日本語](../../docs/releasing.ja.md))
- **Changelogs**: [CHANGELOG.md](../../CHANGELOG.md) ([日本語](../../CHANGELOG.ja.md))

## Repository Conventions & Invariants

1. **Bilingual parity**: Keep paired English/Japanese documents synchronized across `README.md` / `README.ja.md`, `CHANGELOG.md` / `CHANGELOG.ja.md`, `docs/design.md` / `docs/design.ja.md`, and `docs/releasing.md` / `docs/releasing.ja.md`.
2. **Required verification before PRs**: Both checks must pass with zero errors and zero warnings (`components.rules` must remain `0`):
   ```bash
   agy plugin validate --strict .
   python3 -m unittest discover -s tests -v
   ```
3. **Plugin vs. project knowledge boundary**. Keep `.agents/yoshinani/` out of this repository's Git history. [Quota and project data](../../docs/design.md#quota-and-project-data)
4. **Public-repository hygiene**: Never commit secrets, personal local paths, personal email addresses, or stale internal PR/Issue/commit references into public-facing documentation.
5. **Release workflow**: Follow [docs/releasing.md](../../docs/releasing.md) ([日本語](../../docs/releasing.ja.md)). Release preparation PRs must never rename or create repositories, change repository visibility, create/push Git tags, or publish GitHub Releases automatically.
6. **Language conventions** (unless the user explicitly requests otherwise in a prompt):
   - Responses, commit messages, and PR titles/descriptions: **Japanese**
   - Code identifiers and inline comments: **English**
   - User-facing documentation and changelogs: **English (`*.md`) and Japanese (`*.ja.md`)**
