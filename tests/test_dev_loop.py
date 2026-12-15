from __future__ import annotations

import ast
import asyncio
import contextlib
import io
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "yoshinani" / "scripts" / "dev_loop.py"
TREE = ast.parse(SCRIPT.read_text(encoding="utf-8"))
DEV_LOOP = {"__name__": "workflow_unit_test"}
exec(compile(ast.Module(body=TREE.body[:-1], type_ignores=[]), str(SCRIPT), "exec"), DEV_LOOP)


def check(status="passed", reason="", *, command="python3 -m unittest", returncode=0):
    row = {"command": command, "status": status, "excerpt": "Sample tool output"}
    if status in {"passed", "failed"}:
        row["returncode"] = returncode
    return {"status": status, "reason": reason, "checks": [row]}


def approve(**extras):
    return {"verdict": "approve", "summary": "Accepted", "findings": [], **extras}


FINDING = {"severity": "high", "category": "correctness", "path": "app.py", "summary": "Wrong value"}


class AgentHarness:
    """Mock the injected factory, persistent Implementer, and fresh one-shot roles."""

    def __init__(self, **responses):
        self.responses = responses
        self.turns = []
        self.types = []
        self.prompts = []
        self.system_prompts = []

    async def respond(self, name, prompt):
        self.turns.append(name)
        self.prompts.append(prompt)
        response = self.responses[name].pop(0)
        if isinstance(response, Exception):
            raise response
        return response() if callable(response) else response

    def __call__(self, prompt, schema=None, *, role, type_name, workspace):
        self.types.append(type_name)
        if workspace != "inherit":
            raise AssertionError("Unexpected model workspace")
        if schema is None:
            self.system_prompts.append(prompt)
            async def implementer(turn_prompt, turn_schema):
                name = "implement" if turn_schema is DEV_LOOP["IMPLEMENT_SCHEMA"] else "repair"
                return await self.respond(name, turn_prompt)
            return implementer
        return self.respond(role.split()[-1].lower(), prompt)


@unittest.skipUnless(os.name == "posix", "Dynamic Workflow uses anchored POSIX file access")
class TestDynamicWorkflow(unittest.TestCase):
    def setUp(self):
        path = self.enterContext(tempfile.TemporaryDirectory())
        self.parent = Path(path).resolve()
        self.repo = self.parent / "project"
        self.repo.mkdir()
        self.file = self.repo / "app.py"
        self.file.write_text("VALUE = 1\n", encoding="utf-8")

    def run_with(self, harness, options=None, *, phase=lambda _p: None):
        return asyncio.run(DEV_LOOP["run_dev_loop"](
            {"task": "Set the value to 2"} if options is None else options,
            workspace_root=str(self.repo), agent_fn=harness, phase_fn=phase,
        ))

    def implemented(self):
        self.file.write_text("VALUE = 2\n", encoding="utf-8")
        return {"status": "implemented", "summary": "Updated value", "checks_run": ["self report"]}

    def repaired(self):
        self.file.write_text("VALUE = 3\n", encoding="utf-8")
        return {"status": "repaired"}

    def test_implement_verify_review_completes_with_honest_provenance(self):
        (self.repo / "unchanged.txt").write_text("pre-existing changes", encoding="utf-8")
        harness = AgentHarness(implement=[self.implemented], verify=[check()], review=[approve()])
        result = self.run_with(harness)
        self.assertTrue(result["completed"])
        self.assertEqual(result["files_changed"], ["app.py"])
        self.assertEqual(harness.turns, ["implement", "verify", "review"])
        self.assertEqual(harness.types, ["yoshinani-implementer", "yoshinani-verifier", "yoshinani-reviewer"])
        self.assertEqual(result["verification"]["status"], "reported_passed")
        self.assertEqual(result["verification"]["source"], "independent_verifier_report")
        self.assertFalse(result["verification"]["tool_receipts"])
        self.assertNotIn("self report", harness.prompts[-1])

    def test_verification_failure_repairs_reverifies_then_reviews(self):
        harness = AgentHarness(implement=[self.implemented],
                               verify=[check("failed", "Assertion failed", returncode=1), check()],
                               repair=[self.repaired], review=[approve()])
        result = self.run_with(harness)
        self.assertTrue(result["completed"])
        self.assertEqual(result["repair_attempts"], 1)
        self.assertEqual(harness.turns, ["implement", "verify", "repair", "verify", "review"])
        self.assertEqual(len(harness.system_prompts), 1)
        impl_system = harness.system_prompts[0].lower()
        self.assertIn("recurrence risk", impl_system)
        self.assertIn("`decisions` during implementation or in `summary` during repair", impl_system)
        self.assertIn("personal data", impl_system)
        self.assertNotIn("for unsolicited prevention changes only", impl_system.split("never transcribe secrets", 1)[1])
        repair_prompt = harness.prompts[harness.turns.index("repair")].lower()
        self.assertIn("recurrence prevention", repair_prompt)
        self.assertIn("without weakening test coverage", repair_prompt)
        review_prompt = harness.prompts[harness.turns.index("review")].lower()
        self.assertIn("over-abstraction", review_prompt)
        self.assertIn("scope creep", review_prompt)
        self.assertIn("weakened tests", review_prompt)

    def test_review_defect_forces_fresh_verification_and_review(self):
        harness = AgentHarness(implement=[self.implemented], verify=[check(), check(command="new check")],
                               repair=[self.repaired], review=[approve(findings=[FINDING]), approve()])
        result = self.run_with(harness)
        self.assertTrue(result["completed"])
        self.assertEqual(result["verification"]["checks"][0]["command"], "new check")
        self.assertEqual(harness.turns, ["implement", "verify", "review", "repair", "verify", "review"])

    def test_repeat_failure_calls_read_only_analyzer(self):
        fail = check("failed", "Tests failed", returncode=1)
        harness = AgentHarness(implement=[self.implemented], verify=[fail, fail], repair=[self.repaired],
                               analyze=[{"can_fix": False, "root_cause": "Unavailable dependency"}])
        result = self.run_with(harness)
        self.assertEqual(result["outcome"], "blocked_unfixable")
        self.assertEqual(result["repair_attempts"], 1)
        self.assertEqual(harness.types[-1], "yoshinani-reviewer")

    def test_repair_that_changes_no_files_can_resolve_failure(self):
        harness = AgentHarness(implement=[self.implemented],
                               verify=[check("failed", "Environment check", returncode=1), check()],
                               repair=[{"status": "repaired"}], review=[approve()])
        self.assertTrue(self.run_with(harness)["completed"])

    def test_repair_budget_cannot_be_exceeded(self):
        harness = AgentHarness(implement=[self.implemented], verify=[check("failed", "Failed", returncode=1)])
        result = self.run_with(harness, {"task": "Fix value", "max_repairs": 0})
        self.assertEqual(result["outcome"], "halted_repair_budget_exhausted")
        self.assertEqual(result["repair_attempts"], 0)

    def test_denied_unavailable_and_inconsistent_reports_stop_without_repair(self):
        denied = check("denied", "Run command approval was denied")
        unavailable = check("unavailable", "Sandbox unavailable")
        for report, outcome in (
            (denied, "blocked_verification_denied"), (unavailable, "blocked_verification_unavailable"),
            ({**check(), "checks": []}, "blocked_verification_unavailable"),
            (check(returncode=1), "blocked_verification_unavailable"),
            ({**check(), "checks": [*check()["checks"], *denied["checks"]]}, "blocked_verification_denied"),
        ):
            with self.subTest(report=report):
                harness = AgentHarness(implement=[self.implemented], verify=[report])
                result = self.run_with(harness)
                self.assertEqual(result["outcome"], outcome)
                self.assertFalse(result["completed"])
                self.assertEqual(harness.turns, ["implement", "verify"])

    def test_not_run_is_only_accepted_with_review_only_rationale(self):
        report = {"status": "not_run", "checks": [], "reason": "Plain language documentation"}
        def document():
            (self.repo / "README.md").write_text("Document usage", encoding="utf-8")
            return {"status": "implemented"}
        for review, outcome in (
            (approve(review_only_reason="Documentation was checked against the source"), "completed_review_only"),
            (approve(), "incomplete_unverified"),
            (approve(verdict="request_changes", findings=[{**FINDING, "category": "verification"}]),
             "incomplete_unverified"),
            (approve(verdict="blocked", findings=[FINDING]), "blocked_review"),
        ):
            with self.subTest(outcome=outcome):
                harness = AgentHarness(implement=[document], verify=[report], review=[review])
                result = self.run_with(harness)
                self.assertEqual(result["outcome"], outcome)
                self.assertEqual(result["verification"]["status"], "not_run")
                self.assertEqual(harness.turns, ["implement", "verify", "review"])
                (self.repo / "README.md").unlink()

    def test_instruction_and_prose_paths_for_each_change_kind(self):
        for path, review_only in (
            ("agents/reviewer.md", False),
            ("packages/plugin/RuLeS/nested/policy.Md", False),
            ("docs/examples/AGenTS/nested/Reviewer.MD", False),
            ("modules/ClAuDe.Md", False),
            ("modules/CLAUDE.local.MD", False),
            ("packages/AGENTS.override.md", False),
            ("plugin/skills/references/autonomy.md", False),
            ("plugin/commands/check.md", False),
            ("plugin/workflows/check.md", False),
            ("verify.instructions.md", False),
            (".agents/rules/local.md", False),
            ("README.md", True),
            ("docs/nested/design.MD", True),
        ):
            original = {path: "file:644:original"}
            edited = {path: "file:644:edited"}
            for before, after in (({}, original), (original, edited), (original, {})):
                with self.subTest(path=path, before=before, after=after):
                    changes = DEV_LOOP["_changed_paths"](before, after)
                    self.assertEqual(DEV_LOOP["_review_only_paths"](changes, before, after), review_only)

    def test_verification_requires_integer_returncode_only_for_executed_checks(self):
        verify = DEV_LOOP["_verification"]
        for status, code, expected in (("passed", 0, "reported_passed"), ("failed", 1, "failed")):
            for actual in (None, str(code), bool(code), code):
                with self.subTest(status=status, returncode=actual):
                    report = check(status, "Reason", returncode=actual)
                    if actual is None:
                        del report["checks"][0]["returncode"]
                    self.assertEqual(verify(report)["status"], expected if type(actual) is int else "unavailable")
        for status in ("not_run", "denied", "unavailable"):
            with self.subTest(status=status):
                report = check(status, "No command result")
                self.assertEqual(verify(report)["status"], status)
                report["checks"][0]["returncode"] = 0
                self.assertEqual(verify(report)["checks"], [])

    def test_code_and_agent_definition_changes_cannot_complete_without_checks(self):
        report = {"status": "not_run", "checks": [], "reason": "No tests selected"}
        for path in ("app.py", "AGENTS.md", "SKILL.md", "executable.md"):
            with self.subTest(path=path):
                def edit():
                    doc = self.repo / path
                    doc.write_text(doc.read_text(encoding="utf-8") + "\n# Updated" if doc.exists() else "New content",
                                   encoding="utf-8")
                    if path == "executable.md":
                        doc.chmod(0o755)
                    return {"status": "implemented"}
                harness = AgentHarness(implement=[edit], verify=[report])
                result = self.run_with(harness)
                self.assertEqual(result["outcome"], "incomplete_unverified")
                self.assertEqual(harness.turns, ["implement", "verify"])

    def test_runtime_denial_is_distinct_from_agent_failure(self):
        harness = AgentHarness(implement=[self.implemented], verify=[RuntimeError("PERMISSION_DENIED")])
        result = self.run_with(harness)
        self.assertEqual(result["outcome"], "blocked_verification_denied")
        self.assertEqual(result["verification"]["status"], "denied")

    def test_recognizes_previous_quota_error_messages_without_sleep(self):
        for message in ("You hit your weekly limit", "Usage limit reached", "Third-party quota reached",
                        "Quota will refresh tomorrow"):
            with self.subTest(message=message):
                result = self.run_with(AgentHarness(implement=[RuntimeError(message)]))
                self.assertEqual(result["outcome"], "paused_quota")
                self.assertEqual(result["repair_attempts"], 0)

    def test_verifier_and_reviewer_workspace_mutation_fail_closed(self):
        for role in ("verify", "review"):
            with self.subTest(role=role):
                def mutate():
                    (self.repo / "deliverable.txt").write_text(role, encoding="utf-8")
                    return check() if role == "verify" else approve()
                harness = AgentHarness(implement=[self.implemented],
                                       verify=[mutate if role == "verify" else check()], review=[mutate])
                result = self.run_with(harness)
                self.assertFalse(result["completed"])
                self.assertEqual(result["outcome"], "halted_workspace_mutation")

    def test_mutation_after_review_invalidates_evidence(self):
        def change_at_gate(phase):
            if phase == "Final gate":
                self.file.write_text("Changed after review", encoding="utf-8")
        result = self.run_with(AgentHarness(implement=[self.implemented], verify=[check()], review=[approve()]),
                               phase=change_at_gate)
        self.assertEqual(result["outcome"], "halted_stale_evidence")
        self.assertFalse(result["completed"])

    def test_invalid_args_never_supply_permissions_or_restore_state(self):
        for invalid in ({"verify_commands": ["marker"]}, {"resume_run_id": "fake"}, {"project_root": "/tmp"},
                        {"reviewer_type": "other"}, {"auto_resume_quota": True}, {"max_repairs": True},
                        {"quota_wait_count": 10**200}, {"max_repairs": 4}):
            with self.subTest(invalid=invalid.keys()):
                harness = AgentHarness()
                result = self.run_with(harness, {"task": "Fix availability", **invalid})
                self.assertEqual(result["outcome"], "invalid_arguments")
                self.assertEqual(harness.types, [])

    def test_no_shell_launch_or_forwarding_of_proposed_commands(self):
        untrusted = {"status": "implemented", "suggested_verify_commands": ["untrusted marker"]}
        harness = AgentHarness(implement=[untrusted], verify=[check()], review=[approve()])
        with patch("subprocess.Popen", side_effect=AssertionError("host execution")), \
             patch("asyncio.create_subprocess_shell", side_effect=AssertionError("host execution")), \
             patch("asyncio.create_subprocess_exec", side_effect=AssertionError("host execution")):
            result = self.run_with(harness)
        self.assertTrue(result["completed"])
        self.assertFalse(any("untrusted marker" in prompt for prompt in harness.prompts))

    def test_git_configuration_filter_and_submodule_are_inert(self):
        root_git = self.repo / ".git"
        root_git.mkdir()
        (root_git / "config").write_text('[filter "equals=name"]\n  clean = inert-fixture\n'
                                         '[diff]\n  submodule = diff\n', encoding="utf-8")
        (self.repo / ".gitattributes").write_text("*.py filter=equals=name\n", encoding="utf-8")
        nested = self.repo / "nested"
        nested.mkdir()
        (nested / ".git").write_text("gitdir: ../.git/modules/nested\n", encoding="utf-8")
        (nested / "doc.txt").write_text("before", encoding="utf-8")
        nested_config = root_git / "modules" / "nested" / "config"
        nested_config.parent.mkdir(parents=True)
        nested_config.write_text("[diff]\n  external = inert-fixture\n", encoding="utf-8")
        def edit_nested():
            (nested / "doc.txt").write_text("after", encoding="utf-8")
            return self.implemented()
        harness = AgentHarness(implement=[edit_nested], verify=[check()], review=[approve()])
        with patch("subprocess.Popen", side_effect=AssertionError("Git subprocess")), \
             patch("asyncio.create_subprocess_exec", side_effect=AssertionError("Git subprocess")):
            result = self.run_with(harness)
        self.assertTrue(result["completed"])
        self.assertEqual(result["files_changed"], ["app.py", "nested/doc.txt"])

    def test_empty_git_marker_cannot_hide_parent_customizations(self):
        (self.repo / ".git").mkdir()
        (self.parent / "_agent" / "agents").mkdir(parents=True)
        harness = AgentHarness()
        result = self.run_with(harness)
        self.assertEqual(result["outcome"], "halted_workspace_safety")
        self.assertIn("could override", result["reason"])
        self.assertEqual(harness.types, [])

    def test_malformed_and_new_customization_paths_fail_closed(self):
        directory = self.repo / ".agents"
        directory.write_text("not a directory", encoding="utf-8")
        result = self.run_with(AgentHarness())
        self.assertEqual(result["outcome"], "halted_workspace_safety")
        self.assertIn("Unsafe customization directory", result["reason"])
        directory.unlink()

        def write_hook():
            directory.mkdir()
            (directory / "hooks.json").write_text("{}", encoding="utf-8")
            return self.implemented()
        harness = AgentHarness(implement=[write_hook])
        result = self.run_with(harness)
        self.assertEqual(result["outcome"], "halted_workspace_safety")
        self.assertEqual(harness.turns, ["implement"])

    def test_snapshot_failure_stops_instead_of_comparing_empty_workspace(self):
        with patch.dict(DEV_LOOP, {"MAX_BYTES": 1}):
            result = self.run_with(AgentHarness())
        self.assertEqual(result["outcome"], "halted_workspace_safety")
        self.assertIn("byte limit", result["reason"])

    def test_snapshot_does_not_dereference_workspace_symlinks(self):
        external = self.parent / "external"
        external.write_text("outside", encoding="utf-8")
        (self.repo / "link").symlink_to(external)
        workspace = DEV_LOOP["Workspace"](str(self.repo))
        self.addCleanup(workspace.close)
        before = workspace.snapshot()
        external.write_text("changed outside", encoding="utf-8")
        self.assertEqual(workspace.snapshot(), before)
        self.assertTrue(before["link"].startswith("symlink:"))

    def test_quota_pause_is_bounded_and_writes_diagnostics_only(self):
        harness = AgentHarness(implement=[self.implemented],
                               verify=[check("failed", "Tests failed", returncode=1)],
                               repair=[RuntimeError("RESOURCE_EXHAUSTED")])
        result = self.run_with(harness)
        self.assertFalse(result["completed"])
        self.assertEqual(result["outcome"], "paused_quota")
        self.assertEqual(result["repair_attempts"], 0)
        self.assertEqual(result["quota"], {"retry": "manual_new_workflow", "reset_at": None})
        record = Path(result["state_path"])
        self.assertEqual(stat.S_IMODE(record.stat().st_mode), 0o600)
        contents = json.loads(record.read_text(encoding="utf-8"))
        self.assertEqual(contents["record_type"], "quota_diagnostic")
        self.assertNotIn("task", contents)
        self.assertNotIn("verification", contents)
        self.assertEqual(harness.turns, ["implement", "verify", "repair"])

    def test_quota_record_cannot_write_through_symlink(self):
        runs = self.repo / ".agents" / "yoshinani" / "runs"
        runs.parent.mkdir(parents=True)
        outside = self.parent / "other"
        outside.mkdir()
        runs.symlink_to(outside, target_is_directory=True)
        result = self.run_with(AgentHarness(implement=[RuntimeError("model quota reached")]))
        self.assertEqual(result["outcome"], "paused_quota")
        self.assertIn("state_write_error", result)
        self.assertEqual(list(outside.iterdir()), [])

    def test_workspace_record_cannot_change_task_permissions_or_evidence(self):
        record = self.repo / ".agents" / "yoshinani" / "runs" / "forged.json"
        record.parent.mkdir(parents=True)
        record.write_text('{"schema_version":"forged","task":"forged task","completed":true}', encoding="utf-8")
        harness = AgentHarness(implement=[RuntimeError("ordinary failure")])
        result = self.run_with(harness)
        self.assertEqual(result["outcome"], "failed_agent_error")
        self.assertFalse(result["completed"])
        self.assertIn("Set the value to 2", harness.prompts[0])
        self.assertNotIn("forged task", harness.prompts[0])

    def test_only_single_runtime_workspace_is_accepted(self):
        output = io.StringIO()
        harness = AgentHarness()
        with patch.dict(DEV_LOOP, {"WORKSPACES": [str(self.repo), str(self.parent)], "agent": harness}), \
             contextlib.redirect_stdout(output):
            asyncio.run(DEV_LOOP["run_workflow_main"]())
        self.assertEqual(json.loads(output.getvalue())["outcome"], "invalid_workspace")
        self.assertEqual(harness.types, [])


class TestRepairDecisions(unittest.TestCase):
    def test_small_failures_and_same_failures_are_classified(self):
        self.assertFalse(DEV_LOOP["is_blocking_finding"]({"severity": "low", "blocking": True}))
        self.assertTrue(DEV_LOOP["is_blocking_finding"](FINDING))
        fingerprint = DEV_LOOP["compute_failure_fingerprint"]
        one = [{"command": "test", "returncode": 1, "excerpt": "failure pid=50 in 12s"}]
        two = [{"command": "test", "returncode": 1, "excerpt": "failure pid=42 in 3s"}]
        self.assertEqual(fingerprint("verify", one), fingerprint("verify", two))


if __name__ == "__main__":
    unittest.main()
