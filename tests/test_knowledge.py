from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "skills" / "yoshinani" / "scripts" / "knowledge.py"

sys.path.insert(0, str(SCRIPT_PATH.parent))
import knowledge  # noqa: E402


def git(cwd: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return res.stdout.strip()


class TestKnowledgeStore(unittest.TestCase):
    def test_rejects_git_worktree_redirects_outside_checkout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp).resolve()
            project = parent / "repo"
            project.mkdir()
            git(project, "init", "-q")
            sibling = parent / "repo-sibling"
            sibling.mkdir()
            for target in (sibling, parent):
                with self.subTest(target=target):
                    git(project, "config", "core.worktree", str(target))
                    self.assertEqual(Path(git(project, "rev-parse", "--show-toplevel")).resolve(), target)
                    with self.assertRaisesRegex(ValueError, "checkout boundary"):
                        knowledge.resolve_knowledge_path(str(project))
                    self.assertFalse((target / ".agents").exists())

    def test_resolves_linked_worktree_from_nested_input(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "repo"
            project.mkdir()
            git(project, "init", "-q")
            git(project, "-c", "user.name=Test", "-c", "user.email=test@example.com",
                "commit", "--allow-empty", "-qm", "Initial")
            checkout = Path(tmp) / "linked worktree"
            git(project, "worktree", "add", "--detach", str(checkout))
            nested = checkout / "nested"
            nested.mkdir()
            self.assertTrue((checkout / ".git").is_file())
            self.assertEqual(knowledge.resolve_project_root(str(nested)), checkout.resolve())

    def test_read_absent_knowledge_creates_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "proj"
            project.mkdir()
            res = knowledge.read_knowledge(str(project))
            self.assertTrue(res["ok"])
            self.assertFalse(res["exists"])
            self.assertEqual(res["entries"], [])
            self.assertFalse((project / ".agents").exists())

    def test_empty_apply_is_lazy_noop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "proj"
            project.mkdir()
            res = knowledge.apply_knowledge_update({}, project_root=str(project))
            self.assertTrue(res["ok"])
            self.assertEqual(res["status"], "noop")
            self.assertFalse(res["exists"])
            self.assertFalse((project / ".agents").exists())

            res2 = knowledge.apply_knowledge_update(
                {"upsert": [], "remove": ["non-existent"]}, project_root=str(project)
            )
            self.assertTrue(res2["ok"])
            self.assertEqual(res2["status"], "noop")
            self.assertFalse((project / ".agents").exists())

    def test_add_update_read_remove_and_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "proj"
            project.mkdir()

            add_res = knowledge.apply_knowledge_update(
                {
                    "upsert": [
                        {
                            "id": "test-cmd",
                            "title": "Test runner",
                            "confidence": "confirmed",
                            "kind": "verification",
                            "source": "verified",
                            "content": "Run `pytest -q` from root.",
                        },
                        {
                            "id": "layout-note",
                            "title": "Compact controls",
                            "confidence": "observed",
                            "kind": "preference",
                            "source": "inferred",
                            "content": "Existing screens prefer compact mobile controls.",
                        },
                    ]
                },
                project_root=str(project),
                today="2026-11-26",
            )
            self.assertTrue(add_res["ok"])
            self.assertEqual(add_res["added"], ["test-cmd", "layout-note"])
            self.assertEqual(add_res["entry_count"], 2)

            read_res = knowledge.read_knowledge(str(project))
            self.assertTrue(read_res["exists"])
            self.assertIn("## Confirmed", read_res["content"])
            self.assertIn("## Observed (Tentative)", read_res["content"])
            self.assertEqual(len(read_res["entries"]), 2)
            by_id = {e["id"]: e for e in read_res["entries"]}
            self.assertEqual(by_id["test-cmd"]["confidence"], "confirmed")
            self.assertEqual(by_id["layout-note"]["confidence"], "observed")

            # Update existing entry & remove the other
            upd_res = knowledge.apply_knowledge_update(
                {
                    "upsert": [
                        {
                            "id": "test-cmd",
                            "title": "Test runner",
                            "confidence": "confirmed",
                            "kind": "verification",
                            "source": "verified",
                            "content": "Run `pytest -q --maxfail=1` from root.",
                        }
                    ],
                    "remove": ["layout-note"],
                },
                project_root=str(project),
                today="2026-11-27",
            )
            self.assertEqual(upd_res["updated"], ["test-cmd"])
            self.assertEqual(upd_res["removed"], ["layout-note"])
            self.assertEqual(upd_res["entry_count"], 1)

            read_after = knowledge.read_knowledge(str(project))
            self.assertNotIn("## Observed (Tentative)", read_after["content"])
            self.assertIn("--maxfail=1", read_after["content"])

            # Removing last entry cleans up knowledge.md and empty .agents/yoshinani
            clean_res = knowledge.apply_knowledge_update(
                {"remove": ["test-cmd"]}, project_root=str(project)
            )
            self.assertEqual(clean_res["status"], "cleaned")
            self.assertFalse(clean_res["exists"])
            self.assertFalse((project / ".agents").exists())

    def test_cleanup_preserves_other_agents_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "proj"
            (project / ".agents" / "skills").mkdir(parents=True)
            marker = project / ".agents" / "skills" / "keep.txt"
            marker.write_text("keep", encoding="utf-8")

            knowledge.apply_knowledge_update(
                {
                    "upsert": [
                        {
                            "id": "temp-note",
                            "title": "Temp",
                            "content": "Temporary observation.",
                        }
                    ]
                },
                project_root=str(project),
            )
            knowledge.apply_knowledge_update(
                {"remove": ["temp-note"]}, project_root=str(project)
            )
            self.assertFalse((project / ".agents" / "yoshinani").exists())
            self.assertTrue(marker.exists())

    def test_project_isolation_and_git_root_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj_a = Path(tmp) / "project-a"
            proj_b = Path(tmp) / "project-b"
            proj_a.mkdir()
            proj_b.mkdir()
            git(proj_a, "init", "-b", "main")
            nested_a = proj_a / "src" / "sub"
            nested_a.mkdir(parents=True)

            # Writing from a nested directory inside Git repo A anchors to proj_a root
            res_a = knowledge.apply_knowledge_update(
                {
                    "upsert": [
                        {
                            "id": "proj-a-fact",
                            "title": "Project A Fact",
                            "confidence": "confirmed",
                            "content": "Only applies to Project A.",
                        }
                    ]
                },
                project_root=str(nested_a),
            )
            self.assertEqual(Path(res_a["project_root"]), proj_a.resolve())
            self.assertTrue((proj_a / ".agents" / "yoshinani" / "knowledge.md").exists())
            self.assertFalse((nested_a / ".agents").exists())

            # Project B stays completely isolated
            read_b = knowledge.read_knowledge(str(proj_b))
            self.assertFalse(read_b["exists"])
            self.assertEqual(read_b["entries"], [])

    def test_refuses_writing_inside_plugin_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_plugin = Path(tmp) / "fake-plugin"
            fake_plugin.mkdir()
            old_env = os.environ.get("PLUGIN_ROOT")
            os.environ["PLUGIN_ROOT"] = str(fake_plugin)
            try:
                with self.assertRaises(ValueError):
                    knowledge.resolve_knowledge_path(str(fake_plugin))
            finally:
                if old_env is None:
                    os.environ.pop("PLUGIN_ROOT", None)
                else:
                    os.environ["PLUGIN_ROOT"] = old_env

    def test_secret_guardrail_rejects_credentials(self) -> None:
        secret_samples = [
            "Use token ghp_1234567890abcdefghij1234567890 for API calls.",
            "AWS key is AKIAIOSFODNN7EXAMPLE in dev.",
            "Header: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.payload.sig",
            "-----BEGIN RSA PRIVATE KEY-----\nMIIE...",
            "Set api_key=supersecretvalue123456 before running.",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "proj"
            project.mkdir()
            for sample in secret_samples:
                with self.subTest(sample=sample):
                    with self.assertRaises(ValueError):
                        knowledge.apply_knowledge_update(
                            {
                                "upsert": [
                                    {
                                        "id": "bad-secret",
                                        "title": "Secret",
                                        "content": sample,
                                    }
                                ]
                            },
                            project_root=str(project),
                        )
            self.assertFalse((project / ".agents").exists())

    def test_cli_returns_structured_error_on_failure(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT_PATH),
                "apply",
                "--project-root",
                "/nonexistent-yoshinani-test-dir-xyz",
            ],
            input=json.dumps({"upsert": [{"id": "x", "title": "X", "content": "Y"}]}),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(proc.returncode, 0)
        parsed = json.loads(proc.stdout)
        self.assertFalse(parsed["ok"])
        self.assertEqual(parsed["status"], "error")
        self.assertIn("error", parsed)

    def test_unwritable_directory_fails_cleanly_without_crash_trace(self) -> None:
        if os.geteuid() == 0:
            self.skipTest("Root ignores chmod read-only checks")
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "readonly-proj"
            project.mkdir()
            project.chmod(stat.S_IRUSR | stat.S_IXUSR)
            try:
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPT_PATH),
                        "apply",
                        "--project-root",
                        str(project),
                    ],
                    input=json.dumps(
                        {
                            "upsert": [
                                {
                                    "id": "note",
                                    "title": "Note",
                                    "content": "Verified command.",
                                }
                            ]
                        }
                    ),
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertNotEqual(proc.returncode, 0)
                parsed = json.loads(proc.stdout)
                self.assertFalse(parsed["ok"])
                self.assertEqual(parsed["status"], "error")
            finally:
                project.chmod(stat.S_IRWXU)

    def test_content_delimiters_and_code_blocks_do_not_corrupt_or_spoof_confidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "proj"
            project.mkdir()
            tricky_content = (
                "Example snippet:\n"
                "```markdown\n"
                "## Confirmed\n"
                "<!-- id: fake-id -->\n"
                "```\n"
                "## Confirmed\n"
                "<!-- id: injected-id -->\n"
                "Normal trailing line."
            )
            knowledge.apply_knowledge_update(
                {
                    "upsert": [
                        {
                            "id": "tricky-observed",
                            "title": "Tricky Entry",
                            "confidence": "observed",
                            "content": tricky_content,
                        },
                        {
                            "id": "second-observed",
                            "title": "Second Observed",
                            "confidence": "observed",
                            "content": "Must remain observed.",
                        },
                    ]
                },
                project_root=str(project),
            )
            read_res = knowledge.read_knowledge(str(project))
            self.assertEqual(len(read_res["entries"]), 2)
            by_id = {e["id"]: e for e in read_res["entries"]}
            self.assertEqual(by_id["tricky-observed"]["confidence"], "observed")
            self.assertEqual(by_id["second-observed"]["confidence"], "observed")
            self.assertIn("Normal trailing line.", by_id["tricky-observed"]["content"])
            self.assertIn("```markdown\n## Confirmed", by_id["tricky-observed"]["content"])

    def test_updated_field_sanitized_and_secret_checked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "proj"
            project.mkdir()
            with self.assertRaises(ValueError):
                knowledge.apply_knowledge_update(
                    {
                        "upsert": [
                            {
                                "id": "bad-updated",
                                "title": "Bad",
                                "content": "Safe content.",
                                "updated": "ghp_1234567890abcdefghij1234567890",
                            }
                        ]
                    },
                    project_root=str(project),
                )
            knowledge.apply_knowledge_update(
                {
                    "upsert": [
                        {
                            "id": "pipe-updated",
                            "title": "Pipe",
                            "content": "Safe content.",
                            "updated": "2026-11-26 | extra\nline",
                        }
                    ]
                },
                project_root=str(project),
            )
            read_res = knowledge.read_knowledge(str(project))
            self.assertEqual(read_res["entries"][0]["updated"], "2026-11-26 / extra line")

    def test_human_added_heading_without_id_preserved_and_mode_readable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "proj"
            project.mkdir()
            res = knowledge.apply_knowledge_update(
                {
                    "upsert": [
                        {
                            "id": "initial",
                            "title": "Initial",
                            "confidence": "confirmed",
                            "content": "First fact.",
                        }
                    ]
                },
                project_root=str(project),
            )
            kpath = Path(res["path"])
            self.assertEqual(stat.S_IMODE(kpath.stat().st_mode), 0o644)

            # Human manually prepends preamble, adds custom section, and adds heading without id
            original = kpath.read_text(encoding="utf-8")
            human_custom = (
                "Team preamble note.\n\n"
                + original
                + "\n## Team Notes\n\n### Manual Team Note\n\nKeep builds fast.\n"
            )
            kpath.write_text(human_custom, encoding="utf-8")

            upd = knowledge.apply_knowledge_update(
                {
                    "upsert": [
                        {
                            "id": "second",
                            "title": "Second",
                            "confidence": "observed",
                            "content": "Another note.",
                        }
                    ]
                },
                project_root=str(project),
            )
            self.assertEqual(upd["entry_count"], 2)
            after = knowledge.read_knowledge(str(project))
            self.assertIn("Team preamble note.", after["content"])
            self.assertIn("## Team Notes", after["content"])
            self.assertIn("### Manual Team Note", after["content"])
            self.assertIn("Keep builds fast.", after["content"])

            # Removing all managed entries must NOT delete the file when human prose remains
            clean_res = knowledge.apply_knowledge_update(
                {"remove": ["initial", "second"]}, project_root=str(project)
            )
            self.assertTrue(clean_res["exists"])
            self.assertEqual(clean_res["entry_count"], 0)
            after_clean = knowledge.read_knowledge(str(project))
            self.assertIn("Team preamble note.", after_clean["content"])
            self.assertIn("Keep builds fast.", after_clean["content"])

    def test_rejects_symlinks_along_knowledge_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "proj"
            project.mkdir()
            agents_md = project / "AGENTS.md"
            agents_md.write_text("DO NOT OVERWRITE\n", encoding="utf-8")

            # Case 1: knowledge.md is a symlink to ../../AGENTS.md
            yoshinani_dir = project / ".agents" / "yoshinani"
            yoshinani_dir.mkdir(parents=True)
            klink = yoshinani_dir / "knowledge.md"
            klink.symlink_to("../../AGENTS.md")

            with self.assertRaises(ValueError):
                knowledge.apply_knowledge_update(
                    {"upsert": [{"id": "x", "title": "X", "content": "Injected."}]},
                    project_root=str(project),
                )
            self.assertEqual(agents_md.read_text(encoding="utf-8"), "DO NOT OVERWRITE\n")

            # CLI also returns structured JSON error without touching AGENTS.md
            proc = subprocess.run(
                [sys.executable, str(SCRIPT_PATH), "apply", "--project-root", str(project)],
                input=json.dumps({"upsert": [{"id": "x", "title": "X", "content": "Injected."}]}),
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertNotEqual(proc.returncode, 0)
            parsed = json.loads(proc.stdout)
            self.assertFalse(parsed["ok"])
            self.assertEqual(agents_md.read_text(encoding="utf-8"), "DO NOT OVERWRITE\n")

            # Case 2: .agents/yoshinani directory itself is a symlink
            klink.unlink()
            yoshinani_dir.rmdir()
            outside = Path(tmp) / "outside"
            outside.mkdir()
            yoshinani_dir.symlink_to(outside)
            with self.assertRaises(ValueError):
                knowledge.resolve_knowledge_path(str(project))

            # Case 3: .agents directory is a symlink
            yoshinani_dir.unlink()
            (project / ".agents").rmdir()
            (project / ".agents").symlink_to(outside)
            with self.assertRaises(ValueError):
                knowledge.resolve_knowledge_path(str(project))

    def test_broken_fences_and_markers_preserve_existing_file_and_autoclose_new_entry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "proj"
            project.mkdir()
            res = knowledge.apply_knowledge_update(
                {
                    "upsert": [
                        {
                            "id": "entry-one",
                            "title": "Entry One",
                            "confidence": "observed",
                            "content": "```python\nprint('unclosed')\n",
                        },
                        {
                            "id": "entry-two",
                            "title": "Entry Two",
                            "confidence": "observed",
                            "content": "Safe second entry.",
                        },
                    ]
                },
                project_root=str(project),
            )
            # Unclosed fence in new entry content is auto-closed so entry-two stays intact
            read_ok = knowledge.read_knowledge(str(project))
            self.assertEqual(len(read_ok["entries"]), 2)
            self.assertEqual(read_ok["warnings"], [])

            # Now simulate human accidentally leaving an unclosed code fence in knowledge.md
            kpath = Path(res["path"])
            broken_text = kpath.read_text(encoding="utf-8") + "\n```bash\nunclosed\n"
            kpath.write_text(broken_text, encoding="utf-8")

            read_broken = knowledge.read_knowledge(str(project))
            self.assertTrue(read_broken["warnings"])
            self.assertEqual(read_broken["content"], broken_text)

            with self.assertRaises(ValueError):
                knowledge.apply_knowledge_update(
                    {"upsert": [{"id": "new", "title": "New", "content": "Should abort."}]},
                    project_root=str(project),
                )
            # Original file is preserved untouched
            self.assertEqual(kpath.read_text(encoding="utf-8"), broken_text)

    def test_duplicate_upsert_is_noop_and_revision_mismatch_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "proj"
            project.mkdir()
            r1 = knowledge.apply_knowledge_update(
                {
                    "upsert": [
                        {
                            "id": "cmd",
                            "title": "Command",
                            "confidence": "confirmed",
                            "kind": "verification",
                            "source": "verified",
                            "content": "Run unittest.",
                        }
                    ]
                },
                project_root=str(project),
                today="2026-11-26",
            )
            rev1 = r1["revision"]
            self.assertTrue(rev1)

            # Equivalent upsert with a different date is a no-op (no unnecessary churn)
            r2 = knowledge.apply_knowledge_update(
                {
                    "upsert": [
                        {
                            "id": "cmd",
                            "title": "Command",
                            "confidence": "confirmed",
                            "kind": "verification",
                            "source": "verified",
                            "content": "Run unittest.",
                        }
                    ]
                },
                project_root=str(project),
                today="2026-11-27",
            )
            self.assertEqual(r2["status"], "noop")
            self.assertEqual(r2["unchanged"], ["cmd"])
            self.assertEqual(r2["revision"], rev1)

            # Stale expected_revision is rejected
            with self.assertRaises(ValueError):
                knowledge.apply_knowledge_update(
                    {
                        "expected_revision": "stale-rev",
                        "upsert": [{"id": "cmd2", "title": "Cmd2", "content": "Another."}],
                    },
                    project_root=str(project),
                )

    def test_legacy_markerless_format_upgraded_non_destructively(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "proj"
            yoshinani_dir = project / ".agents" / "yoshinani"
            yoshinani_dir.mkdir(parents=True)
            kpath = yoshinani_dir / "knowledge.md"
            kpath.write_text(
                "# Project Knowledge (Yoshinani)\n\n"
                "Human intro paragraph.\n\n"
                "## Confirmed\n\n"
                "<!-- id: legacy-fact -->\n"
                "### Legacy Fact\n"
                "- **Kind**: constraint | **Updated**: 2026-11-26 | **Source**: user\n\n"
                "Keep legacy compatibility.\n\n"
                "### Unmanaged Manual Heading\n\n"
                "Human note after legacy block.\n",
                encoding="utf-8",
            )

            res = knowledge.apply_knowledge_update(
                {
                    "upsert": [
                        {
                            "id": "new-fact",
                            "title": "New Fact",
                            "confidence": "confirmed",
                            "content": "Added cleanly.",
                        }
                    ]
                },
                project_root=str(project),
            )
            self.assertEqual(res["entry_count"], 2)
            text = kpath.read_text(encoding="utf-8")
            self.assertIn("Human intro paragraph.", text)
            self.assertIn("### Unmanaged Manual Heading", text)
            self.assertIn("Human note after legacy block.", text)
            self.assertIn("<!-- /id: legacy-fact -->", text)
            self.assertIn("<!-- /id: new-fact -->", text)


if __name__ == "__main__":
    unittest.main()
