from __future__ import annotations

import ast
import json
import re
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DATA = Path(".agents") / "yoshinani"


def source_paths() -> list[Path]:
    if (REPO_ROOT / ".git").exists():
        tracked = subprocess.run(["git", "ls-files", "-z"], cwd=REPO_ROOT, check=True, capture_output=True)
        return [REPO_ROOT / name for name in tracked.stdout.decode("utf-8").split("\x00") if name]
    return [path for path in REPO_ROOT.rglob("*") if path.is_file() and "__pycache__" not in path.parts]

PERSONAL_ENV_PATTERNS = (
    re.compile(r"/home/[a-zA-Z0-9._-]+"),
    re.compile(r"/Users/[a-zA-Z0-9._-]+"),
    re.compile(r"C:\\Users\\"),
)


def parse_frontmatter(path: Path) -> tuple[dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise AssertionError(f"{path} missing opening YAML frontmatter delimiter")
    end_idx = text.find("\n---\n", 4)
    if end_idx == -1:
        raise AssertionError(f"{path} missing closing YAML frontmatter delimiter")
    fm_block = text[4:end_idx]
    body = text[end_idx + 5 :]

    parsed: dict[str, str] = {}
    current_key: str | None = None
    for line in fm_block.splitlines():
        if not line.strip():
            continue
        if re.match(r"^[A-Za-z0-9_-]+:", line):
            key, val = line.split(":", 1)
            current_key = key.strip()
            cleaned = val.strip()
            parsed[current_key] = "" if cleaned in {">-", "|", ">", "|-"} else cleaned.strip("\"'")
        elif current_key and line.startswith((" ", "\t")):
            sep = " " if parsed[current_key] else ""
            parsed[current_key] += sep + line.strip()
    return parsed, body


class TestPluginStructure(unittest.TestCase):
    def test_plugin_manifest_valid(self) -> None:
        manifest_path = REPO_ROOT / "plugin.json"
        self.assertTrue(manifest_path.exists())
        data = json.loads(manifest_path.read_text(encoding="utf-8"))

        self.assertRegex(data["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertEqual(data["name"], "yoshinani")
        self.assertTrue(data["displayName"])
        self.assertRegex(
            data["version"],
            r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$",
        )
        if "license" in data:
            self.assertIsInstance(data["license"], str)
            self.assertTrue(data["license"].strip())
        self.assertTrue(data["description"])
        self.assertLessEqual(len(data.get("suggestedPrompts", [])), 3)

        logo_path = REPO_ROOT / data["logo"]
        self.assertTrue(logo_path.is_file(), f"Missing logo asset: {logo_path}")

    def test_skills_frontmatter_and_triggers(self) -> None:
        skills_dir = REPO_ROOT / "skills"
        skill_files = sorted(skills_dir.glob("*/SKILL.md"))
        self.assertGreaterEqual(len(skill_files), 2)

        for skill_md in skill_files:
            fm, _body = parse_frontmatter(skill_md)
            self.assertEqual(fm.get("name"), skill_md.parent.name)
            desc = fm.get("description", "")
            self.assertTrue(1 <= len(desc) <= 1024, f"{skill_md} description out of bounds: {len(desc)}")

        primary_fm, _ = parse_frontmatter(skills_dir / "yoshinani" / "SKILL.md")
        desc = primary_fm["description"]
        # Bilingual triggers + explicit non-trigger guardrails
        self.assertIn("よしなに", desc)
        self.assertIn("leave the how", desc.lower())
        self.assertIn("do not activate", desc.lower())

        reflect_fm, _ = parse_frontmatter(skills_dir / "yoshinani-reflect" / "SKILL.md")
        self.assertEqual(reflect_fm.get("disable-model-invocation"), "true")

    def test_agents_frontmatter_valid(self) -> None:
        agents_dir = REPO_ROOT / "agents"
        agent_files = sorted(agents_dir.glob("*.md"))
        self.assertGreaterEqual(len(agent_files), 2)

        names = set()
        for agent_md in agent_files:
            fm, body = parse_frontmatter(agent_md)
            self.assertTrue(fm.get("name"))
            self.assertTrue(fm.get("description"))
            self.assertTrue(body.strip())
            names.add(fm["name"])

        self.assertEqual(names, {"yoshinani", "yoshinani-implementer", "yoshinani-reviewer", "yoshinani-verifier"})
        for role, policy, tools in (
            ("reviewer", "off", ["read_file", "finish"]),
            ("verifier", "sandbox", ["read_file", "run_command", "finish"]),
        ):
            with self.subTest(role=role):
                frontmatter, _ = parse_frontmatter(agents_dir / f"yoshinani-{role}.md")
                for key, value in {"mainAgent": "false", "subagent": "true", "inheritMcp": "false",
                                   "inheritCustomizations": "false", "commandExecutionPolicy": policy}.items():
                    self.assertEqual(frontmatter[key], value)
                self.assertEqual(re.findall(r"- (\w+)", frontmatter["tools"]), tools)

    def test_dev_loop_has_run_workflow_entrypoint(self) -> None:
        path = REPO_ROOT / "skills" / "yoshinani" / "scripts" / "dev_loop.py"
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        self.assertTrue(tree.body)
        last = tree.body[-1]
        self.assertIsInstance(last, ast.Expr)
        self.assertIsInstance(last.value, ast.Await)

        self.assertEqual({script.name for script in path.parent.glob("*.py")}, {"dev_loop.py", "knowledge.py"})
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                self.assertNotIn("subprocess", [alias.name for alias in node.names])
            if isinstance(node, ast.Attribute):
                self.assertNotIn(node.attr, {"system", "popen", "create_subprocess_exec", "create_subprocess_shell"})

    def test_bilingual_readmes_exist_and_cross_link(self) -> None:
        en = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        ja = (REPO_ROOT / "README.ja.md").read_text(encoding="utf-8")
        self.assertIn("README.ja.md", en)
        self.assertIn("README.md", ja)
        self.assertIn("agy plugin install", en)
        self.assertIn("agy plugin install", ja)
        self.assertIn("Language Preferences", en)
        self.assertIn("言語指定ガイド", ja)
        for text in (en, ja):
            self.assertIn("yoshinani-verifier", text)
            self.assertIn("reported_passed", text)
            self.assertIn("paused_quota", text)

    def test_removed_features_are_not_documented_as_available(self) -> None:
        for path in source_paths():
            if path.suffix == ".md" and path.is_file():
                text = path.read_text(encoding="utf-8")
                for value in ("dev_loop_cli.py", "--auto-resume-quota", "resume_run_id", "agy usage --json"):
                    self.assertNotIn(value, text, str(path))
                self.assertNotRegex(text, r"(?<![\w-])--verify(?![\w-])", str(path))

    def test_light_does_not_launch_the_dynamic_workflow(self) -> None:
        skill = (REPO_ROOT / "skills" / "yoshinani" / "SKILL.md").read_text(encoding="utf-8")
        light = skill.split("- **Light tier**", 1)[1].split("- **Standard tier**", 1)[0]
        self.assertNotIn("run_workflow", light)
        self.assertNotIn("yoshinani-verifier", light)

    def test_encode_enforce_reflect_and_recall_boundaries(self) -> None:
        skill = (REPO_ROOT / "skills" / "yoshinani" / "SKILL.md").read_text(encoding="utf-8").lower()
        reflect = (REPO_ROOT / "skills" / "yoshinani-reflect" / "SKILL.md").read_text(encoding="utf-8").lower()
        curation = (
            REPO_ROOT / "skills" / "yoshinani" / "references" / "knowledge-curation.md"
        ).read_text(encoding="utf-8").lower()
        implementer = (REPO_ROOT / "agents" / "yoshinani-implementer.md").read_text(encoding="utf-8").lower()

        # Reflect stays read-only on deliverables and does not restart loops or store prevention TODOs.
        for doc in (reflect, curation):
            self.assertIn("not** modify product code or tests", doc)
            self.assertIn("new implementation", doc)
            self.assertIn("todo", doc)
        self.assertIn("do not modify product code or tests", skill)

        # Recall stays scoped to relevant entries and protects local-only personal/secret/path data.
        for doc in (skill, curation):
            self.assertIn("relevant to the current task", doc)
            self.assertIn("personal data", doc)
            self.assertIn("absolute paths", doc)

        # Implementer keeps visibility protection unconditional and aligns reporting with output schemas.
        self.assertIn("`decisions` during implementation or in `summary` during repair", implementer)
        self.assertIn("personal data", implementer)
        self.assertNotIn(
            "unsolicited recurrence-prevention changes",
            implementer.split("never transcribe secrets", 1)[1],
        )

    def test_bilingual_design_docs_exist_and_cross_link(self) -> None:
        en = (REPO_ROOT / "docs" / "design.md").read_text(encoding="utf-8")
        ja = (REPO_ROOT / "docs" / "design.ja.md").read_text(encoding="utf-8")
        self.assertIn("design.ja.md", en)
        self.assertIn("design.md", ja)

    def test_bilingual_releasing_docs_exist_and_cross_link(self) -> None:
        en = (REPO_ROOT / "docs" / "releasing.md").read_text(encoding="utf-8")
        ja = (REPO_ROOT / "docs" / "releasing.ja.md").read_text(encoding="utf-8")
        self.assertIn("releasing.ja.md", en)
        self.assertIn("releasing.md", ja)
        self.assertIn("Pre-Publication Audit", en)
        self.assertIn("<COMMIT_SHA>", en)
        self.assertIn("v1.0.0", en)
        self.assertIn("公開前監査", ja)
        self.assertIn("<COMMIT_SHA>", ja)
        self.assertIn("v1.0.0", ja)

    def test_workspace_agents_rule_placement_and_links(self) -> None:
        workspace_agents = REPO_ROOT / ".agents" / "rules" / "AGENTS.md"
        self.assertTrue(workspace_agents.is_file(), "Missing .agents/rules/AGENTS.md")
        content = workspace_agents.read_text(encoding="utf-8")
        self.assertIn("docs/releasing.md", content)
        self.assertIn("docs/releasing.ja.md", content)
        self.assertIn("docs/design.md", content)

        # Keep root AGENTS.md (validator warning) and rules/AGENTS.md (plugin-wide injection) absent.
        self.assertFalse((REPO_ROOT / "AGENTS.md").exists())
        self.assertFalse((REPO_ROOT / "rules" / "AGENTS.md").exists())
        for path in source_paths():
            self.assertFalse(path.relative_to(REPO_ROOT).is_relative_to(RUNTIME_DATA), f"Runtime data in source: {path}")

    def test_release_metadata_and_license_consistent(self) -> None:
        license_path = REPO_ROOT / "LICENSE"
        self.assertTrue(license_path.is_file(), "Missing LICENSE file")
        self.assertIn("MIT License", license_path.read_text(encoding="utf-8"))

        manifest = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))
        version = manifest["version"]

        changelog_en_path = REPO_ROOT / "CHANGELOG.md"
        changelog_ja_path = REPO_ROOT / "CHANGELOG.ja.md"
        self.assertTrue(changelog_en_path.is_file(), "Missing CHANGELOG.md")
        self.assertTrue(changelog_ja_path.is_file(), "Missing CHANGELOG.ja.md")
        changelog_en = changelog_en_path.read_text(encoding="utf-8")
        changelog_ja = changelog_ja_path.read_text(encoding="utf-8")
        self.assertIn("CHANGELOG.ja.md", changelog_en)
        self.assertIn("CHANGELOG.md", changelog_ja)
        release_heading_re = re.compile(rf"^## \[{re.escape(version)}\](?: - (\d{{4}}-\d{{2}}-\d{{2}}))?$", re.MULTILINE)
        initial_section_re = re.compile(
            r"^## \[0\.1\.0\](?: - \d{4}-\d{2}-\d{2})?\n.*?(?=^## \[|^\[[^\]]+\]:|\Z)",
            re.MULTILINE | re.DOTALL,
        )
        commit_hash_re = re.compile(r"\b(?=[0-9a-f]{7,40}\b)(?=[0-9a-f]*[0-9])(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b")
        for changelog in (changelog_en, changelog_ja):
            self.assertIn("## [Unreleased]", changelog)
            self.assertRegex(changelog, release_heading_re)
            initial_match = initial_section_re.search(changelog)
            self.assertIsNotNone(initial_match, "Missing ## [0.1.0] section")
            initial_section = initial_match.group(0)
            self.assertIsNone(re.search(r"#\d+\b", initial_section))
            self.assertIsNone(commit_hash_re.search(initial_section))
        self.assertEqual(release_heading_re.search(changelog_en).group(1), release_heading_re.search(changelog_ja).group(1))

        en_readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        ja_readme = (REPO_ROOT / "README.ja.md").read_text(encoding="utf-8")
        for readme in (en_readme, ja_readme):
            self.assertIn("LICENSE", readme)
            self.assertIn("CHANGELOG.md", readme)
            self.assertIn("CHANGELOG.ja.md", readme)
            self.assertIn("v1.0.0", readme)
        self.assertIn("docs/releasing.md", en_readme)
        self.assertIn("docs/releasing.ja.md", ja_readme)

    def test_no_personal_environment_or_private_leaks(self) -> None:
        checked_suffixes = {".md", ".json", ".py", ".svg", ".yml", ".yaml"}
        for path in source_paths():
            if not path.is_file() or path.suffix not in checked_suffixes:
                continue
            if path == Path(__file__).resolve():
                continue
            text = path.read_text(encoding="utf-8")
            for pattern in PERSONAL_ENV_PATTERNS:
                self.assertIsNone(
                    pattern.search(text),
                    f"Personal/private pattern {pattern.pattern!r} matched in {path}",
                )


if __name__ == "__main__":
    unittest.main()
