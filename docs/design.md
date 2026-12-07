# Yoshinani Design

[日本語版はこちら (Japanese)](./design.ja.md)

## Native workflow and tiering

The `yoshinani` Commander and skill scale from Light (direct implementation and checks), through Standard (independent read-only review when warranted), to Deep (`run_workflow`). Deep needs a trusted user-scoped installation, a single Linux workspace, and Antigravity's terminal sandbox. Dedicated subagents avoid the Orchestrator child-session behavior observed with `type_name="self"`.

| Role | Native tool surface |
| --- | --- |
| Implementer | Persistent implementation and repair session under Antigravity's project policies. |
| Verifier | Fresh `yoshinani-verifier` with `read_file`, `run_command`, and `finish`. Sandbox-only auto-execution policy, no MCP, no inherited customizations. |
| Reviewer / Root-Cause Analyzer | Fresh `yoshinani-reviewer` with `read_file` and `finish`, command execution off, no MCP, no inherited customizations. |
| Workflow script | Holds the original in-memory task and baseline, checks transitions and repair budget, compares filesystem snapshots, and records quota diagnostics. |

The documented Antigravity API injects `finish` for structured workflow outputs. The explicit lists include it to support selection under the tool allowlist. `commandExecutionPolicy: sandbox` sets the agent's auto-execution policy. The actual containment and approvals are controlled by Antigravity and the parent environment. Enable Terminal Sandbox and refuse unsandboxed requests. The script never overrides the controls or calls a host shell. [Official agent configuration](https://antigravity.google/docs/build-plugins/) and [Dynamic Workflow API](https://antigravity.google/docs/dynamic-workflows/).

## Evidence and repair transitions

After implementation, a fresh Verifier discovers relevant checks without inheriting Implementer command suggestions. It returns commands, verdicts, observed exit codes when available, and excerpts. The Python code checks internal consistency and labels success `reported_passed`. The injected API does not expose the child's tool receipts. Inspect the native command trace for direct evidence. A model's report can be incomplete; Reviewer assesses the quality of the evidence.

For each `passed` or `failed` check, the Python validator requires an integer `returncode` consistent with the status. Omit `returncode` when the command did not run. The Antigravity structured-output schema keeps this field optional so it can represent both cases, and Python enforces the status-dependent rule.

A reported command failure triggers bounded repair. Review findings can also trigger repair, with fresh verification and review each time. A repeated failure can trigger read-only analysis. Denial, unavailable tools, and a blocked review stop the loop. `not_run` may complete as `completed_review_only` for ordinary Markdown or reStructuredText changes with a Reviewer rationale. Files changing during protected phases or after review invalidate current evidence.

## Filesystem and customization boundary

The script runs no Git or shell subprocess. It compares in-memory snapshots from the actual runtime workspace, using POSIX directory descriptors and no-follow opens. It hashes file contents without sending them to agents, and supplies a changed-path list. It includes ordinary submodule files, skips `.git` metadata, selected dependency/cache directories, and quota diagnostics, and never follows workspace symlinks. History, index-only changes, transient changes reverted between scans, and external state are outside its scope. Invalid paths, unsupported file types, concurrent traversal changes, or scan limits stop the workflow. Linux is the target. Native Windows does not provide this workflow's required file operations.

The guard checks the runtime workspace and its ancestors before each agent turn, regardless of Git markers. It refuses agent/plugin definitions and manifests, hooks, MCP server configuration, sidecars, redirects, and malformed customization directories. Trusted user-level configuration and the Antigravity permission boundary are prerequisites. Use ordinary interactive features if a workspace must provide executable customizations. The before/after checks are supplemental detection and cannot isolate concurrent same-user processes.

For workspaces under `$HOME`, ancestor checks can refuse global settings such as `$HOME/.gemini/config.json`. The workflow opens each component of the workspace path with `O_NOFOLLOW` and stops if the workspace or a parent directory is a symlink. Deep Dynamic Workflows require a trusted user-scoped plugin installation. Workspace-scoped installations support interactive features only.

## Quota and project data

When the runtime surfaces a recognizable model quota error, the workflow stops without charging a repair attempt for the interrupted turn. A best-effort, write-only diagnostic contains phase and repair count. No disk record can restore a task, baseline or verdict. After recovery, start a fresh workflow and inspect partial work against the original task. The plugin does not wait or poll, and does not change session billing. Disable Use AI Credits in the parent session and check the account billing mode.

Knowledge remains in `.agents/yoshinani/knowledge.md` under the target project, separate from the installed plugin. Its Confirmed and Observed entries provide context and keep their existing optimistic revision, symlink, and best-effort secret checks. Never commit local runtime data in the Yoshinani repository. Standalone headless orchestration is outside v0.1.0.

The interactive knowledge helper accepts a Git root only when it matches the nearest checkout marker enclosing the resolved input path. A non-Git input uses its own directory.
