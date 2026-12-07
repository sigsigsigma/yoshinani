# Yoshinani Release Policy & Workflow

[日本語版はこちら (Japanese)](./releasing.ja.md)

This document defines how Yoshinani versions are decided, audited before publication, prepared via Release PRs, and published as immutable Git tags and GitHub Releases.

## 1. Versioning Policy (Semantic Versioning 2.0.0)

`plugin.json`'s `"version"` field (`X.Y.Z`) is the canonical version source of truth. Each release aligns:

- `"version": "X.Y.Z"` in [plugin.json](../plugin.json)
- Git annotated tag `vX.Y.Z`
- Heading `## [X.Y.Z] - YYYY-MM-DD` in both [CHANGELOG.md](../CHANGELOG.md) and [CHANGELOG.ja.md](../CHANGELOG.ja.md)

### Determining the Next Version from Diffs

Inspect all commits and merged PRs since the previous release tag (`git log <prev-tag>..HEAD` or `git diff <prev-tag>..HEAD`):

- **Initial release baseline**: When no prior GitHub Release or Git tag exists yet, start at **`0.1.0`** (`v0.1.0`).
- **Pre-`v1.0.0` (`0.y.z`) compatibility**. Specifications, CLI options and output, skill and agent behavior, and plugin interfaces may change across releases.
  - **Patch (`0.y.Z+1`)**: Bug fixes, documentation updates, test additions, CI maintenance, or internal refactoring with no new user-facing capability and no breaking contract change.
  - **Minor (`0.Y+1.0`)**: New user-facing features, CLI subcommands or flags, skills/agents, or incompatible behavioral/schema/interface changes during `0.x` development (explicitly marked under `### Changed` or `### Breaking` in `CHANGELOG.md` and `CHANGELOG.ja.md`).
  - **Major (`1.0.0`+)**: Intentional promotion to stable `1.0.0` once APIs, CLI contracts, and plugin structure stabilize, followed by strict SemVer (`MAJOR.MINOR.PATCH`) where breaking changes bump `MAJOR`.

### CHANGELOG Release Date Policy

- The `YYYY-MM-DD` date in `## [X.Y.Z] - YYYY-MM-DD` (in both `CHANGELOG.md` and `CHANGELOG.ja.md`) must match the **actual publication date** (UTC `YYYY-MM-DD`, or the actual release date when published).
- If merging or publication happens on a different date from when the Release PR was opened, update the date in both changelogs before merging and tagging.

### Tag Immutability Policy

- **Published tags (`vX.Y.Z`) are immutable in principle**: Never delete, move, retag, or force-push an already published tag.
- If a defect is discovered after publication, fix it on `main` and publish a new release (for example, a patch release `vX.Y.(Z+1)`).
- Only extraordinary security or legal incidents may justify retracting or replacing a release, accompanied by explicit disclosure in the release notes and changelogs.

While the initial release date is unknown, leave both `## [0.1.0]` headings undated. Add the same actual publication date to both before publishing.

## 2. Pre-Publication Audit

Before publishing any release (and especially before the initial public OSS release), complete all of the following audit checks:

1. **Secrets & credentials audit**: Inspect tracked and packaged files to confirm no API keys, tokens, private keys, `.env` files, or credentials are present.
2. **Privacy & dangling-reference audit**: Verify no personal email addresses, local user home directory paths, internal environment URLs, or stale references to unpublished/private PR numbers, Issue numbers, or commit hashes remain in public-facing documentation.
3. **License & manifest audit**: Confirm `LICENSE` is present at the repository root, `plugin.json` metadata (`version`, `license`, `author`, `repository`, `homepage`) is accurate, and no unattributed third-party assets or code are bundled.
4. **Repository hygiene audit**: Confirm tracked source and the export exclude `.agents/yoshinani/`, caches, and temporary artifacts; verify `agy plugin validate --strict .` passes with 0 errors and 0 warnings (`components.rules: 0`) and `python3 -m unittest discover -s tests -v` passes completely.
5. **Independent review**: Conduct an independent read-only review of the release preparation diff against this policy before merging.
6. **Initial OSS publication from an audited clean-history repository**: When publishing the initial OSS release by creating a new public repository from the audited source tree without carrying over Private development history:
   - Export only the audited source tree into the new repository (do not import Private git history).
   - Confirm again that public documentation contains no stale Private PR/Issue numbers or commit hashes and that `CHANGELOG.md` / `CHANGELOG.ja.md` dates match the actual publication date.
   - Push the audited initial commit to `main` on the new public repository, wait for CI to pass on that exact commit, and create `v0.1.0` pointing explicitly to that CI-verified commit SHA.

Export only tracked source from the audited commit for the initial public repository. Keep private Git history, archive branches, local diagnostics and the deferred standalone headless runner outside the export.

Before initial publication, run one native Dynamic Workflow with authenticated `agy 1.5.25` on Linux in a disposable repository containing only dummy data. Enable Terminal Sandbox and disable Use AI Credits first. Confirm Implementer → Verifier → Reviewer, a sandboxed Verifier command and structured output, a read-only Reviewer tool list with `finish`, and `reported_passed` at completion. Record quota-stop mocks separately from observations on a real quota event, and do not deliberately exhaust live quota.

## 3. Release Preparation PR Checklist

Release preparation is submitted as a pull request against `main` (`release/vX.Y.Z`) and **never** renames/creates repositories, switches repository visibility, creates/pushes tags, or publishes GitHub Releases automatically.

1. Check current GitHub Releases, tags, and `git log <prev-tag>..HEAD` on `main`, and decide the target version `X.Y.Z` per Section 1.
2. Create branch `release/vX.Y.Z` from up-to-date `main`.
3. Update `"version"` in `plugin.json` to `"X.Y.Z"`.
4. Update both `CHANGELOG.md` and `CHANGELOG.ja.md`:
   - Move items from `## [Unreleased]` into `## [X.Y.Z] - YYYY-MM-DD` (using the planned/actual publication date, categorized under `Added`, `Changed`, `Fixed`, etc.) and leave `## [Unreleased]` empty for upcoming work.
   - Update the bottom comparison links (`[Unreleased]` and `[X.Y.Z]`) in both files.
5. Run local deterministic verification from the repository root:
   ```bash
   agy plugin validate --strict .
   python3 -m unittest discover -s tests -v
   ```
   Both must pass with 0 errors and 0 warnings (`rules: 0`).
6. Complete the Pre-Publication Audit (Section 2).
7. Open a PR from `release/vX.Y.Z` to `main` including:
   - Version decision rationale based on the diff since the previous release.
   - Verification and audit results.
   - A ready-to-publish draft of GitHub Release notes and a post-merge checklist.
8. Right before merge/publication, ensure `YYYY-MM-DD` in `CHANGELOG.md` and `CHANGELOG.ja.md` matches the actual publication date.

## 4. Manual Tagging & Publication Steps (After PR Merge)

Once the release PR passes CI and is merged into `main` (or the audited source commit is pushed to `main` for initial clean-history publication):

1. Fetch `origin/main`, identify the exact commit SHA `<COMMIT_SHA>` that passed GitHub Actions CI, and verify its tree:
   ```bash
   git fetch origin main
   # Confirm GitHub Actions CI succeeded on <COMMIT_SHA> on origin/main
   git show --stat <COMMIT_SHA>
   ```
2. Create an annotated tag pointing explicitly to that CI-verified `<COMMIT_SHA>` (never tag an unverified moving branch head) and push only that tag:
   ```bash
   git tag -a vX.Y.Z <COMMIT_SHA> -m "Release vX.Y.Z"
   git push origin refs/tags/vX.Y.Z
   ```
3. Publish the GitHub Release referencing the pushed tag explicitly (via GitHub UI or `gh release create vX.Y.Z --verify-tag --title "vX.Y.Z" --notes-file <notes.md>`).
4. **Post-release smoke test**: Run `agy plugin install https://github.com/sigsigsigma/yoshinani` (and `agy plugin list` / `agy agents`) to confirm clean installation from GitHub.
