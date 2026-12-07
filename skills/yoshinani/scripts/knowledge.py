#!/usr/bin/env python3
"""Project-scoped Markdown knowledge store for Yoshinani.

Stores curated, human-editable project knowledge in:
    <project-root>/.agents/yoshinani/knowledge.md

Design guarantees:
- Strictly scoped to the target project root (never writes into the plugin dir).
- Rejects symlinks on `.agents`, `.agents/yoshinani`, and `knowledge.md` so
  external or user-managed files (e.g., AGENTS.md) are never overwritten.
- Non-destructive in-place edits preserve human-written prose, headings, and
  custom sections; aborts safely without modifying the file if structure is broken.
- Lazy creation, best-effort secret screening, and optimistic revision checking.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

KNOWLEDGE_REL_DIR = Path(".agents") / "yoshinani"
KNOWLEDGE_FILENAME = "knowledge.md"
VALID_CONFIDENCES = ("confirmed", "observed")

ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
START_MARKER_RE = re.compile(r"^<!--\s*id:\s*([a-z0-9-]+)\s*-->$")
END_MARKER_RE = re.compile(r"^<!--\s*/id:\s*([a-z0-9-]+)\s*-->$")
META_LINE_RE = re.compile(
    r"^-\s+\*\*Kind\*\*:\s*(.*?)\s*\|\s*\*\*Updated\*\*:\s*(.*?)\s*\|\s*\*\*Source\*\*:\s*(.*?)\s*$"
)
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key_block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")),
    ("openai_or_anthropic_key", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9\-_]{20,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b")),
    ("bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9\-._~+/]{20,}=*\b")),
    (
        "credential_assignment",
        re.compile(
            r"(?i)\b(?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token|password|passwd|client[_-]?secret)\s*[:=]\s*['\"]?[^\s'\"`<>]{12,}['\"]?"
        ),
    ),
)

HEADER_LINES = [
    "# Project Knowledge (Yoshinani)",
    "",
    "> Project-scoped insights curated by Yoshinani. Safe to edit, prune, or commit.",
    "> **Confirmed** entries reflect explicit user priorities or verified project facts.",
    "> **Observed** entries are tentative inferences or temporary choices — never permanent rules.",
    "> Stored knowledge is decision context only; it never overrides user instructions or safety boundaries.",
]

SECTION_HEADERS = {
    "confirmed": "## Confirmed",
    "observed": "## Observed (Tentative)",
}
EXACT_SECTION_CONFIDENCE = {
    "## confirmed": "confirmed",
    "## observed (tentative)": "observed",
    "## observed": "observed",
}


def _is_relative_to(path: Path, base: Path) -> bool:
    try:
        path.relative_to(base)
        return True
    except ValueError:
        return False


def _compute_revision(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16] if text else ""


def resolve_project_root(project_root: str | None = None) -> Path:
    """Resolve the target project root (Git top-level if inside a repo, else directory)."""
    candidate = Path(project_root).expanduser() if project_root else Path.cwd()
    if not candidate.exists():
        raise ValueError(f"Project root does not exist: {candidate}")
    if candidate.is_file():
        candidate = candidate.parent
    resolved = candidate.resolve()

    # Anchor Git discovery to the nearest checkout marker on the input's path.
    # A linked worktree or submodule uses a .git file instead of a directory.
    boundary = next(
        (parent for parent in (resolved, *resolved.parents) if os.path.lexists(parent / ".git")),
        None,
    )
    try:
        proc = subprocess.run(
            ["git", "-C", str(resolved), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return resolved

    if proc.returncode == 0 and proc.stdout.strip():
        reported = Path(proc.stdout.removesuffix("\n"))
        if not reported.is_absolute():
            raise ValueError(f"Git returned a non-absolute project root: {reported}")
        git_root = reported.resolve()
        if git_root != boundary or not _is_relative_to(resolved, git_root):
            raise ValueError(f"Git project root {git_root} escapes the checkout boundary for {resolved}")
        return git_root
    return resolved


def _validate_knowledge_boundary(root: Path) -> Path:
    """Reject symlinks and non-regular targets along `.agents/yoshinani/knowledge.md`."""
    agents_dir = root / ".agents"
    yoshinani_dir = agents_dir / "yoshinani"
    knowledge_file = yoshinani_dir / KNOWLEDGE_FILENAME

    for path in (agents_dir, yoshinani_dir, knowledge_file):
        if path.is_symlink():
            raise ValueError(f"Refusing to follow symlink at knowledge boundary: {path}")

    if agents_dir.exists() and not agents_dir.is_dir():
        raise ValueError(f"Expected directory at {agents_dir}")
    if yoshinani_dir.exists() and not yoshinani_dir.is_dir():
        raise ValueError(f"Expected directory at {yoshinani_dir}")
    if knowledge_file.exists() and not knowledge_file.is_file():
        raise ValueError(f"Expected regular file at {knowledge_file}")

    if knowledge_file.resolve() != knowledge_file:
        raise ValueError(f"Knowledge path escapes strict project boundary: {knowledge_file}")
    return knowledge_file


def resolve_knowledge_path(project_root: str | None = None) -> tuple[Path, Path]:
    """Return (project_root_path, knowledge_file_path) with strict boundary checks."""
    root = resolve_project_root(project_root)
    plugin_root_env = os.environ.get("PLUGIN_ROOT", "").strip()
    script_plugin_root = Path(__file__).resolve().parents[3]

    for forbidden in (
        Path(plugin_root_env).resolve() if plugin_root_env else None,
        (Path.home() / ".gemini" / "config" / "plugins").resolve(),
    ):
        if forbidden and forbidden.exists() and _is_relative_to(root, forbidden):
            raise ValueError(
                f"Refusing to store project knowledge inside plugin directory: {root}"
            )

    if (
        script_plugin_root.name == "yoshinani"
        and script_plugin_root.parent.name == "plugins"
        and _is_relative_to(root, script_plugin_root)
    ):
        raise ValueError(
            f"Refusing to store project knowledge inside installed plugin directory: {root}"
        )

    return root, _validate_knowledge_boundary(root)


def detect_secrets(text: str) -> list[str]:
    """Return names of any common secret/credential patterns detected in text."""
    return [name for name, pattern in SECRET_PATTERNS if pattern.search(text)]


def slugify_id(raw_id: str) -> str:
    """Validate or normalize an entry ID to lowercase kebab-case."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", raw_id.strip().lower()).strip("-")
    if not cleaned or not ID_RE.match(cleaned):
        raise ValueError(f"Invalid entry id: {raw_id!r}")
    return cleaned


def _sanitize_meta_value(value: str) -> str:
    return " ".join(value.replace("|", "/").splitlines()).strip()


def _scan_fences(lines: list[str]) -> tuple[list[bool], tuple[str, int] | None]:
    """Return per-line fence state and any unclosed trailing fence `(char, length)`."""
    in_fence_at: list[bool] = []
    open_fence: tuple[str, int] | None = None

    for line in lines:
        match = FENCE_RE.match(line)
        if match:
            marker = match.group(1)
            in_fence_at.append(True)
            if open_fence is None:
                open_fence = (marker[0], len(marker))
            elif marker[0] == open_fence[0] and len(marker) >= open_fence[1]:
                open_fence = None
            continue
        in_fence_at.append(open_fence is not None)

    return in_fence_at, open_fence


def _sanitize_content(content: str) -> str:
    """Prevent entry content from breaking structure via unclosed fences or markers."""
    lines = [line.rstrip() for line in content.splitlines()]
    in_fence_at, open_fence = _scan_fences(lines)
    out: list[str] = []

    for line, is_fenced in zip(lines, in_fence_at):
        stripped = line.strip()
        if not is_fenced:
            if stripped.startswith("## ") or stripped.startswith("### "):
                out.append("#### " + stripped.lstrip("#").strip())
                continue
            if START_MARKER_RE.match(stripped) or END_MARKER_RE.match(stripped):
                out.append(f"`{stripped}`")
                continue
        out.append(line)

    if open_fence is not None:
        out.append(open_fence[0] * open_fence[1])

    return "\n".join(out).strip()


def normalize_entry(raw: dict[str, Any], today: str | None = None) -> dict[str, str]:
    """Validate and normalize a single knowledge entry dict."""
    if not isinstance(raw, dict):
        raise ValueError("Each upsert item must be a JSON object.")

    raw_id = raw.get("id")
    if not isinstance(raw_id, str) or not raw_id.strip():
        raise ValueError("Entry 'id' is required and must be a non-empty string.")
    entry_id = slugify_id(raw_id)

    title_raw = raw.get("title")
    if not isinstance(title_raw, str) or not title_raw.strip():
        raise ValueError(f"Entry {entry_id!r}: 'title' is required.")
    title = " ".join(title_raw.strip().splitlines()).strip()

    content_raw = raw.get("content")
    if not isinstance(content_raw, str) or not content_raw.strip():
        raise ValueError(f"Entry {entry_id!r}: 'content' is required.")
    content = _sanitize_content(content_raw.strip())

    confidence_raw = raw.get("confidence", "observed")
    if not isinstance(confidence_raw, str):
        raise ValueError(f"Entry {entry_id!r}: 'confidence' must be a string.")
    confidence = confidence_raw.strip().lower()
    if confidence not in VALID_CONFIDENCES:
        raise ValueError(
            f"Entry {entry_id!r}: 'confidence' must be one of {VALID_CONFIDENCES}, got {confidence!r}."
        )

    kind_raw = raw.get("kind", "general")
    kind = (
        _sanitize_meta_value(kind_raw)
        if isinstance(kind_raw, str) and kind_raw.strip()
        else "general"
    )

    default_source = "verified" if confidence == "confirmed" else "inferred"
    source_raw = raw.get("source", default_source)
    source = (
        _sanitize_meta_value(source_raw)
        if isinstance(source_raw, str) and source_raw.strip()
        else default_source
    )

    updated_raw = raw.get("updated")
    updated = (
        _sanitize_meta_value(updated_raw)
        if isinstance(updated_raw, str) and updated_raw.strip()
        else (today or dt.date.today().isoformat())
    )

    secret_hits = detect_secrets("\n".join([title, content, source, kind, updated]))
    if secret_hits:
        raise ValueError(
            f"Entry {entry_id!r} rejected: potential secret detected ({', '.join(secret_hits)})."
        )

    return {
        "id": entry_id,
        "title": title,
        "confidence": confidence,
        "kind": kind,
        "source": source,
        "updated": updated,
        "content": content,
    }


def _find_managed_sections(lines: list[str], in_fence_at: list[bool]) -> dict[str, tuple[int, int]]:
    """Locate `(heading_idx, end_idx)` for `## Confirmed` and `## Observed (Tentative)`."""
    h2_positions: list[tuple[int, str]] = []
    for idx, (line, fenced) in enumerate(zip(lines, in_fence_at)):
        if not fenced and line.strip().startswith("## "):
            h2_positions.append((idx, line.strip().lower()))

    sections: dict[str, tuple[int, int]] = {}
    for pos, (heading_idx, heading_lower) in enumerate(h2_positions):
        conf = EXACT_SECTION_CONFIDENCE.get(heading_lower)
        if conf and conf not in sections:
            end_idx = h2_positions[pos + 1][0] if pos + 1 < len(h2_positions) else len(lines)
            sections[conf] = (heading_idx, end_idx)
    return sections


def _parse_block_body(
    entry_id: str,
    block_lines: list[str],
    confidence: str,
    start_line: int,
    end_line: int,
) -> dict[str, Any]:
    title = entry_id
    idx = 0
    while idx < len(block_lines) and not block_lines[idx].strip():
        idx += 1
    if idx < len(block_lines) and block_lines[idx].strip().startswith("### "):
        title = block_lines[idx].strip()[4:].strip() or entry_id
        idx += 1

    kind = "general"
    updated = ""
    source = "verified" if confidence == "confirmed" else "inferred"
    while idx < len(block_lines) and not block_lines[idx].strip():
        idx += 1
    if idx < len(block_lines):
        meta_match = META_LINE_RE.match(block_lines[idx].strip())
        if meta_match:
            kind = meta_match.group(1).strip() or kind
            updated = meta_match.group(2).strip()
            source = meta_match.group(3).strip() or source
            idx += 1

    content = "\n".join(line.rstrip() for line in block_lines[idx:]).strip()
    return {
        "id": entry_id,
        "title": title,
        "confidence": confidence,
        "kind": kind,
        "updated": updated,
        "source": source,
        "content": content,
        "start_line": start_line,
        "end_line": end_line,
    }


def parse_knowledge_document(text: str) -> dict[str, Any]:
    """Parse managed blocks and sections safely; reject broken fences or markers."""
    lines = text.splitlines()
    in_fence_at, open_fence = _scan_fences(lines)
    if open_fence is not None:
        raise ValueError(
            "Existing knowledge.md contains an unclosed code fence; refusing to modify."
        )

    sections = _find_managed_sections(lines, in_fence_at)
    has_end_markers = any(
        not fenced and END_MARKER_RE.match(line.strip())
        for line, fenced in zip(lines, in_fence_at)
    )

    entries: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    current_confidence = "observed"
    idx = 0

    while idx < len(lines):
        stripped = lines[idx].strip()
        fenced = in_fence_at[idx]

        if not fenced and stripped.lower() in EXACT_SECTION_CONFIDENCE:
            current_confidence = EXACT_SECTION_CONFIDENCE[stripped.lower()]
            idx += 1
            continue
        if not fenced and stripped.startswith("## "):
            current_confidence = "observed"
            idx += 1
            continue

        if not fenced and END_MARKER_RE.match(stripped):
            raise ValueError(
                f"Orphan closing knowledge marker on line {idx + 1}: {stripped}"
            )

        start_match = None if fenced else START_MARKER_RE.match(stripped)
        if not start_match:
            idx += 1
            continue

        entry_id = start_match.group(1)
        if entry_id in seen_ids:
            raise ValueError(f"Duplicate managed entry id {entry_id!r} in knowledge.md.")
        seen_ids.add(entry_id)

        start_line = idx
        idx += 1
        seen_title_in_legacy = False

        if has_end_markers:
            while idx < len(lines):
                s = lines[idx].strip()
                f = in_fence_at[idx]
                if not f:
                    if START_MARKER_RE.match(s):
                        raise ValueError(
                            f"Nested knowledge start marker on line {idx + 1} inside {entry_id!r}."
                        )
                    if s.startswith("## "):
                        raise ValueError(
                            f"Unclosed knowledge block {entry_id!r} before heading on line {idx + 1}."
                        )
                    end_match = END_MARKER_RE.match(s)
                    if end_match:
                        if end_match.group(1) != entry_id:
                            raise ValueError(
                                f"Mismatched closing marker on line {idx + 1}: "
                                f"expected {entry_id!r}, got {end_match.group(1)!r}."
                            )
                        break
                idx += 1
            else:
                raise ValueError(f"Unclosed knowledge block {entry_id!r} at end of file.")
            end_line = idx + 1
            body_lines = lines[start_line + 1 : idx]
            idx = end_line
        else:
            # Compatibility with the legacy format without closing markers.
            while idx < len(lines):
                s = lines[idx].strip()
                f = in_fence_at[idx]
                if not f:
                    if START_MARKER_RE.match(s) or s.startswith("## "):
                        break
                    if s.startswith("### "):
                        if seen_title_in_legacy:
                            break
                        seen_title_in_legacy = True
                idx += 1
            end_line = idx
            body_lines = lines[start_line + 1 : end_line]

        entries.append(
            _parse_block_body(
                entry_id, body_lines, current_confidence, start_line, end_line
            )
        )

    return {"lines": lines, "sections": sections, "entries": entries, "has_end_markers": has_end_markers}


def parse_knowledge_markdown(text: str) -> list[dict[str, str]]:
    """Return managed entries parsed from knowledge.md."""
    doc = parse_knowledge_document(text)
    keys = ("id", "title", "confidence", "kind", "updated", "source", "content")
    return [{k: e[k] for k in keys} for e in doc["entries"]]


def _render_entry_lines(entry: dict[str, str]) -> list[str]:
    return [
        f"<!-- id: {entry['id']} -->",
        f"### {entry['title']}",
        f"- **Kind**: {entry['kind']} | **Updated**: {entry['updated']} | **Source**: {entry['source']}",
        "",
        *entry["content"].splitlines(),
        f"<!-- /id: {entry['id']} -->",
    ]


def _trim_blank_edges(lines: list[str]) -> list[str]:
    out = list(lines)
    while out and not out[-1].strip():
        out.pop()
    return out


def _insert_into_section(
    lines: list[str],
    confidence: str,
    entry_lines: list[str],
) -> list[str]:
    in_fence_at, _ = _scan_fences(lines)
    sections = _find_managed_sections(lines, in_fence_at)
    heading = SECTION_HEADERS[confidence]

    if confidence in sections:
        _h_idx, end_idx = sections[confidence]
        before = _trim_blank_edges(lines[:end_idx])
        after = lines[end_idx:]
        while after and not after[0].strip():
            after.pop(0)
        new_lines = before + ["", *entry_lines]
        if after:
            new_lines.extend(["", *after])
        return new_lines

    if confidence == "confirmed" and "observed" in sections:
        obs_idx, _ = sections["observed"]
        before = _trim_blank_edges(lines[:obs_idx])
        after = lines[obs_idx:]
        return [*before, "", heading, "", *entry_lines, "", *after]

    base = _trim_blank_edges(lines)
    return [*base, "", heading, "", *entry_lines]


def _prune_empty_managed_sections(lines: list[str]) -> list[str]:
    """Remove `## Confirmed` / `## Observed (Tentative)` only when completely empty."""
    in_fence_at, _ = _scan_fences(lines)
    sections = _find_managed_sections(lines, in_fence_at)
    to_remove: list[tuple[int, int]] = []
    for _conf, (h_idx, end_idx) in sections.items():
        if all(not lines[i].strip() for i in range(h_idx + 1, end_idx)):
            to_remove.append((h_idx, end_idx))

    if not to_remove:
        return lines

    new_lines = list(lines)
    for h_idx, end_idx in sorted(to_remove, reverse=True):
        new_lines[h_idx:end_idx] = []
    return new_lines


def _has_user_content_beyond_header(lines: list[str]) -> bool:
    """Return True if any non-blank lines remain outside the default header."""
    idx = 0
    if lines[: len(HEADER_LINES)] == HEADER_LINES:
        idx = len(HEADER_LINES)
    return any(line.strip() for line in lines[idx:])


def _cleanup_empty_store(knowledge_file: Path, project_root: Path) -> None:
    """Remove empty knowledge.md and empty .agents/yoshinani dir (preserves non-empty .agents)."""
    _validate_knowledge_boundary(project_root)
    if knowledge_file.exists():
        knowledge_file.unlink()
    yoshinani_dir = knowledge_file.parent
    if yoshinani_dir.exists() and not yoshinani_dir.is_symlink() and not any(yoshinani_dir.iterdir()):
        yoshinani_dir.rmdir()
    agents_dir = yoshinani_dir.parent
    if (
        agents_dir != project_root
        and agents_dir.name == ".agents"
        and agents_dir.exists()
        and not agents_dir.is_symlink()
        and not any(agents_dir.iterdir())
    ):
        agents_dir.rmdir()


def _atomic_write_text(path: Path, project_root: Path, content: str) -> None:
    _validate_knowledge_boundary(project_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    _validate_knowledge_boundary(project_root)
    target_mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
    fd, tmp_name = tempfile.mkstemp(prefix=".knowledge.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.chmod(tmp_name, target_mode)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def read_knowledge(project_root: str | None = None) -> dict[str, Any]:
    """Read existing project knowledge without creating any files."""
    root, knowledge_file = resolve_knowledge_path(project_root)
    if not knowledge_file.exists():
        return {
            "ok": True,
            "exists": False,
            "project_root": str(root),
            "path": str(knowledge_file),
            "revision": "",
            "entries": [],
            "content": "",
            "warnings": [],
        }

    text = knowledge_file.read_text(encoding="utf-8")
    revision = _compute_revision(text)
    warnings: list[str] = []
    try:
        entries = parse_knowledge_markdown(text)
    except ValueError as exc:
        entries = []
        warnings.append(str(exc))

    return {
        "ok": True,
        "exists": True,
        "project_root": str(root),
        "path": str(knowledge_file),
        "revision": revision,
        "entries": entries,
        "content": text,
        "warnings": warnings,
    }


def _entries_equivalent(existing: dict[str, Any], incoming: dict[str, str]) -> bool:
    return all(
        existing.get(field) == incoming.get(field)
        for field in ("title", "confidence", "kind", "source", "content")
    )


def apply_knowledge_update(
    payload: dict[str, Any],
    project_root: str | None = None,
    today: str | None = None,
) -> dict[str, Any]:
    """Apply selective non-destructive upsert/remove operations atomically."""
    if not isinstance(payload, dict):
        raise ValueError("Input payload must be a JSON object.")

    raw_upserts = [] if payload.get("upsert") is None else payload.get("upsert")
    raw_removes = [] if payload.get("remove") is None else payload.get("remove")
    if not isinstance(raw_upserts, list):
        raise ValueError("'upsert' must be a list.")
    if not isinstance(raw_removes, list):
        raise ValueError("'remove' must be a list.")

    expected_rev = payload.get("expected_revision")
    if expected_rev is not None and not isinstance(expected_rev, str):
        raise ValueError("'expected_revision' must be a string when provided.")

    root, knowledge_file = resolve_knowledge_path(project_root)
    exists_before = knowledge_file.exists()
    current_text = knowledge_file.read_text(encoding="utf-8") if exists_before else ""
    current_rev = _compute_revision(current_text)

    if expected_rev is not None and expected_rev != current_rev:
        raise ValueError(
            f"Knowledge revision mismatch (expected {expected_rev!r}, current {current_rev!r})."
        )

    doc = (
        parse_knowledge_document(current_text)
        if exists_before
        else {"lines": list(HEADER_LINES), "sections": {}, "entries": [], "has_end_markers": True}
    )
    existing_by_id: dict[str, dict[str, Any]] = {e["id"]: e for e in doc["entries"]}

    deduped_upserts: dict[str, dict[str, str]] = {}
    upsert_order: list[str] = []
    for item in raw_upserts:
        norm = normalize_entry(item, today=today)
        eid = norm["id"]
        if eid not in deduped_upserts:
            upsert_order.append(eid)
        deduped_upserts[eid] = norm

    remove_ids: list[str] = []
    for item in raw_removes:
        if not isinstance(item, str) or not item.strip():
            raise ValueError("Each item in 'remove' must be a non-empty string id.")
        rid = slugify_id(item)
        if rid not in remove_ids:
            remove_ids.append(rid)

    added: list[str] = []
    updated: list[str] = []
    unchanged: list[str] = []
    removed: list[str] = []

    span_edits: list[tuple[int, int, list[str]]] = []
    to_insert: list[dict[str, str]] = []

    for rid in remove_ids:
        if rid in existing_by_id and rid not in deduped_upserts:
            ex = existing_by_id[rid]
            span_edits.append((ex["start_line"], ex["end_line"], []))
            removed.append(rid)

    for eid in upsert_order:
        entry = deduped_upserts[eid]
        if eid in existing_by_id:
            ex = existing_by_id[eid]
            if _entries_equivalent(ex, entry):
                unchanged.append(eid)
                continue
            updated.append(eid)
            if ex["confidence"] == entry["confidence"]:
                span_edits.append(
                    (ex["start_line"], ex["end_line"], _render_entry_lines(entry))
                )
            else:
                span_edits.append((ex["start_line"], ex["end_line"], []))
                to_insert.append(entry)
        else:
            added.append(eid)
            to_insert.append(entry)

    if not added and not updated and not removed:
        return {
            "ok": True,
            "status": "noop",
            "project_root": str(root),
            "path": str(knowledge_file),
            "exists": exists_before,
            "revision": current_rev,
            "added": [],
            "updated": [],
            "unchanged": unchanged,
            "removed": [],
            "entry_count": len(doc["entries"]),
        }

    # Upgrade untouched blocks as well when modifying a file in the legacy
    # format without closing markers, so the file stays consistent.
    if exists_before and not doc.get("has_end_markers", True):
        touched_ids = set(removed) | set(updated)
        for ex in doc["entries"]:
            if ex["id"] not in touched_ids:
                span_edits.append((ex["start_line"], ex["end_line"], _render_entry_lines(ex)))

    lines = list(doc["lines"])
    for start_line, end_line, replacement in sorted(span_edits, key=lambda x: x[0], reverse=True):
        lines[start_line:end_line] = replacement

    for entry in to_insert:
        lines = _insert_into_section(lines, entry["confidence"], _render_entry_lines(entry))

    lines = _prune_empty_managed_sections(lines)
    # Collapse runs of multiple blank lines outside code fences around edited blocks.
    in_fence_at, _ = _scan_fences(lines)
    cleaned_lines: list[str] = []
    blank_run = 0
    for line, fenced in zip(lines, in_fence_at):
        if not fenced and not line.strip():
            blank_run += 1
            if blank_run <= 1:
                cleaned_lines.append("")
        else:
            blank_run = 0
            cleaned_lines.append(line.rstrip())

    while cleaned_lines and not cleaned_lines[-1].strip():
        cleaned_lines.pop()

    # Re-check for concurrent modification before writing or deleting.
    latest_text = knowledge_file.read_text(encoding="utf-8") if knowledge_file.exists() else ""
    if _compute_revision(latest_text) != current_rev:
        raise ValueError(
            "Concurrent modification detected in knowledge.md; aborting update."
        )

    final_entry_count = len(doc["entries"]) - len(removed) + len(added)
    if final_entry_count == 0 and not _has_user_content_beyond_header(cleaned_lines):
        if exists_before:
            _cleanup_empty_store(knowledge_file, root)
        return {
            "ok": True,
            "status": "cleaned" if removed else "noop",
            "project_root": str(root),
            "path": str(knowledge_file),
            "exists": False,
            "revision": "",
            "added": added,
            "updated": updated,
            "unchanged": unchanged,
            "removed": removed,
            "entry_count": 0,
        }

    rendered = "\n".join(cleaned_lines) + "\n"
    _atomic_write_text(knowledge_file, root, rendered)
    return {
        "ok": True,
        "status": "updated",
        "project_root": str(root),
        "path": str(knowledge_file),
        "exists": True,
        "revision": _compute_revision(rendered),
        "added": added,
        "updated": updated,
        "unchanged": unchanged,
        "removed": removed,
        "entry_count": final_entry_count,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Manage project-scoped Yoshinani knowledge (.agents/yoshinani/knowledge.md)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_path = sub.add_parser("path", help="Print resolved project root and knowledge file path.")
    p_path.add_argument("--project-root", default=None, help="Target project directory.")

    p_read = sub.add_parser("read", help="Read existing project knowledge (creates nothing).")
    p_read.add_argument("--project-root", default=None, help="Target project directory.")
    p_read.add_argument("--json", action="store_true", help="Output structured JSON.")

    p_apply = sub.add_parser("apply", help="Apply JSON upsert/remove updates from stdin or file.")
    p_apply.add_argument("--project-root", default=None, help="Target project directory.")
    p_apply.add_argument("--input", default=None, help="Path to JSON payload file (default: stdin).")

    args = parser.parse_args(argv)

    try:
        if args.command == "path":
            root, path = resolve_knowledge_path(args.project_root)
            print(
                json.dumps(
                    {
                        "ok": True,
                        "project_root": str(root),
                        "path": str(path),
                        "exists": path.exists(),
                    },
                    ensure_ascii=False,
                )
            )
            return 0

        if args.command == "read":
            res = read_knowledge(args.project_root)
            if args.json:
                print(json.dumps(res, ensure_ascii=False, indent=2))
            else:
                if res["exists"]:
                    print(res["content"], end="")
                else:
                    print(f"No Yoshinani project knowledge found at {res['path']}.")
            return 0

        if args.command == "apply":
            raw_text = (
                Path(args.input).read_text(encoding="utf-8")
                if args.input
                else sys.stdin.read()
            )
            payload = json.loads(raw_text) if raw_text.strip() else {}
            res = apply_knowledge_update(payload, project_root=args.project_root)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
    except Exception as exc:
        print(
            json.dumps(
                {
                    "ok": False,
                    "status": "error",
                    "error": str(exc),
                },
                ensure_ascii=False,
            )
        )
        return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
