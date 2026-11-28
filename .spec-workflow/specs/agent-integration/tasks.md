# Tasks Document

Phases follow design.md "Rollout / Phasing": A core and dry run, B registry and schema, C MCP server, D skill and installer, E docs and checks. Each phase ends green (`uv run pytest`, `uv run ruff check`, `uv run ruff format --check`). Commands are moved one group at a time with the existing suite and the `--help` snapshots as the safety net.

- [x] 1.0 Phase A — action layer and dry run
  - [x] 1.1 Baselines
    - Files: none in the repo; notes go in the implementation log
    - Record the current `uv run pytest` and `uv run ruff check` results. Confirm `tests/commands/test_cli_help.py` snapshots cover the root and every command. Generate a reference project (`new`, then one of every `add-*` command) into the scratchpad, outside the repo, and keep it for the final `diff -r`
    - Purpose: Evidence that nothing user-visible changes while commands are moved
    - _Leverage: `tests/commands/test_cli_help.py`, `tests/commands/snapshots/`, `tests/e2e`_
    - _Requirements: 1.3_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: QA engineer for CLI tools | Task: Capture the before-state per design.md 'Testing Strategy': pytest and ruff baseline, confirm the help snapshots, and build a reference generated tree outside the repo | Restrictions: Do not change production code or tests; keep the reference tree in the scratchpad | Success: Baseline numbers and the reference tree path are in the implementation log; log-implementation, then mark [x] in tasks.md_

  - [x] 1.2 Error codes and action types
    - Files: `src/django_octave/errors.py`, `src/django_octave/actions/__init__.py` (new), `src/django_octave/actions/base.py` (new), `tests/test_errors.py`, `tests/actions/test_base.py` (new)
    - Add `OctaveError.code` (class attribute defaulting to the class name, overridable) and `MissingArgumentError(OctaveError, ValueError)`, `PathOutsideRootError(OctaveError, ValueError)`. Add `Action`, `ActionOutcome`, `ActionResult`, `FileChange`, `FileDelta` exactly as in design.md Component 1 (frozen, slotted dataclasses; `ActionResult.to_dict()` for the wire format)
    - Purpose: The shared vocabulary every later task uses
    - _Leverage: `errors.py`, the exception-table test in `tests/test_errors.py`_
    - _Requirements: 1.1, 1.2, 1.4, 3.4_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Add the error code attribute and the new exceptions, and the dataclasses of design.md Component 1 and 'Data Models' | Restrictions: `actions/` imports no Typer, Rich or MCP; keep every existing exception name and base; no import cycles; `to_dict` output matches the design's wire format | Success: Tests cover code defaults and overrides, to_dict shape, frozen/slots behaviour; existing exception tests still pass; ruff clean; log + mark [x]_

  - [x] 1.3 Tree snapshot, copy and diff
    - Files: `src/django_octave/rollback.py` (rename `_snapshot` to public `snapshot_tree`, record mtimes), `src/django_octave/actions/tree.py` (new), `tests/actions/test_tree.py` (new)
    - Promote the snapshot helper, keeping `rollback_on_error` behaviour identical. Add `copy_project(root, dest)` (skips `IGNORED_DIRS`, does not follow symlinks, preserves mtimes) and `diff_trees(before, after)` returning `FileDelta`s: created, modified, deleted, and `REWRITTEN_SAME` (identical bytes, changed mtime), with `difflib.unified_diff` for text and a "binary file changed" marker otherwise
    - Purpose: Change tracking and the scratch copy for dry runs
    - _Leverage: `rollback.py` `_snapshot`, `IGNORED_DIRS`; `tests/test_rollback.py`_
    - _Requirements: 1.1, 2.1, 2.4_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Implement design.md Components 3 (tree part) and the snapshot promotion | Restrictions: Do not change what rollback_on_error restores or verifies; update the existing callers of the renamed function; documented best-effort wording for REWRITTEN_SAME in the docstring | Success: tests for each delta kind, binary files, ignored dirs, symlinks not followed, mtime preserved by copy; tests/test_rollback.py unchanged and passing; log + mark [x]_

  - [x] 1.4 Path sandbox
    - Files: `src/django_octave/actions/sandbox.py` (new), `tests/actions/test_sandbox.py` (new)
    - `resolve_inside(root, candidate)` (resolves symlinks, requires `is_relative_to(root)`, raises `PathOutsideRootError`) and `check_no_escaping_symlinks(project_root)` (one walk, refuses a symlink that resolves outside the project)
    - Purpose: Confine MCP calls to the allowed root and close the symlink gap in the snapshot
    - _Leverage: `rollback.IGNORED_DIRS`, `safe_names`_
    - _Requirements: 3.5_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Security-minded Python engineer | Task: Implement design.md Component 4 (sandbox) | Restrictions: Resolve before comparing; no string prefix checks; messages show paths relative to the root only; no filesystem writes | Success: Tests for `..` traversal, absolute outside path, symlinked dir and file escaping, symlink staying inside, the root itself, nonexistent target under root (for `new`); log + mark [x]_

  - [x] 1.5 `run_action`
    - Files: `src/django_octave/actions/runner.py` (new), `tests/actions/test_runner.py` (new)
    - Implement `run_action(action, args, *, dry_run=False, root=None)` per design.md Component 3: validate args, sandbox check when `root` is given, snapshot, for a dry run copy to a temp directory and rewrite `args.path` (deleted in `finally`), run inside `rollback_on_error`, snapshot again, build `ActionResult` with deltas and diffs, substitute `{project_root}` in `next_steps` with the real path
    - Purpose: The single place that decides real versus dry run
    - _Leverage: `actions/tree.py`, `actions/sandbox.py`, `rollback_on_error`_
    - _Requirements: 1.1, 1.2, 1.4, 2.1, 2.3_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Implement design.md Component 3 and Key decision 1 | Restrictions: A dry run must never touch the real tree; the scratch directory is removed even on error; no printing or sys.exit; an action's own OctaveError propagates unchanged | Success: Tests with a toy action: real run reports created/modified; dry run leaves the tree byte-identical and returns the same deltas; failing action leaves the tree unchanged; scratch dir gone after error; `{project_root}` replaced by the real path and never the scratch path; log + mark [x]_

  - [x] 1.6 Pilot: `add-model` onto an action
    - Files: `src/django_octave/actions/add_model.py` (new), `src/django_octave/commands/add_model.py`, `tests/actions/test_add_model.py` (new)
    - Move the body of the command into `run(args: AddModelArgs) -> ActionOutcome` (detect, validate, parse fields, resolve related names, `write_model`, `sync_api_stubs`), with the summary lines from the current Rich Markdown returned as `notes`/`next_steps`. The Typer command keeps its signature and prompts, builds `AddModelArgs`, calls `run_action`, and prints the same Markdown. Missing app or model in `run` raises `MissingArgumentError`
    - Purpose: Fix the pattern that the other twelve commands copy
    - _Leverage: `commands/add_model.py`, `prompts/add_model.py`, `commands/_common.handle_errors`, `tests/commands/test_add_model.py`_
    - _Requirements: 1.1, 1.2, 1.3, 1.4_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python/Typer engineer | Task: Move add-model onto the action layer per design.md Components 1-2 | Restrictions: `--help` text, prompts, printed output and exit codes stay byte-identical; do not edit existing tests; the action module imports no Typer or Rich; args dataclass fields carry a `description` in metadata taken from the current option help | Success: tests/commands/test_add_model.py and the help snapshots pass unchanged; new tests call the action directly (success, missing argument, force); `ACTION` constant defined; log + mark [x]_

  - [x] 1.7 Move `add-serializer`, `add-viewset`, `add-admin`, `add-test`
    - Files: `src/django_octave/actions/{add_serializer,add_viewset,add_admin,add_test}.py` (new), the matching `src/django_octave/commands/*.py`, `tests/actions/` tests
    - Same pattern as 1.6, using `resolve_target`. `add-viewset` keeps `validate_tag` first and its `rollback_on_error` scope
    - Purpose: The four model-targeting commands
    - _Leverage: task 1.6 as the template, `resolve_target`_
    - _Requirements: 1.1, 1.2, 1.3, 1.4_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python/Typer engineer | Task: Move the four commands onto actions following task 1.6 | Restrictions: no change to messages, validation order or rollback scope; do not edit existing tests; no unrelated refactors | Success: existing command tests and help snapshots pass unchanged; one direct action test each; log + mark [x]_

  - [x] 1.8 Move `add`, `add-permission`, `add-action`, `add-task`
    - Files: `src/django_octave/actions/{add_app,add_permission,add_action,add_task}.py` (new), the matching `src/django_octave/commands/*.py`, `tests/actions/` tests
    - Same pattern as 1.6. The `add` command's action is named `add_app`
    - Purpose: The remaining app-level commands
    - _Leverage: task 1.6 as the template_
    - _Requirements: 1.1, 1.2, 1.3, 1.4_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python/Typer engineer | Task: Move the four commands onto actions following task 1.6 | Restrictions: as task 1.7 | Success: as task 1.7; log + mark [x]_

  - [x] 1.9 Move `add-celery`, `add-frontend`, `add-frontend-crud`
    - Files: `src/django_octave/actions/{add_celery,add_frontend,add_frontend_crud}.py` (new), the matching `src/django_octave/commands/*.py`, `tests/actions/` tests
    - Same pattern as 1.6. Keep the two-step error prefixes (`"Frontend setup failed"`, `"CRUD generation failed"`) by raising the same messages from the action
    - Purpose: The multi-file and frontend commands
    - _Leverage: task 1.6 as the template, `frontend_gen`, `celery_gen`_
    - _Requirements: 1.1, 1.2, 1.3, 1.4_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python/Typer engineer | Task: Move the three commands onto actions following task 1.6 | Restrictions: as task 1.7; frontend tests that need Node stay skipped exactly as today | Success: as task 1.7; log + mark [x]_

  - [x] 1.10 Move `new`
    - Files: `src/django_octave/actions/new_project.py` (new), `src/django_octave/commands/new.py`, `tests/actions/test_new_project.py` (new)
    - `NewProjectArgs(name, path, database, docker, multitenancy, frontend, register, crud, force, celery)` with all prompts resolved by the CLI; the action runs `render_project_report`, then the optional frontend, CRUD and Celery steps, and returns the "overwrote N files" line as a note. For a dry run the scratch parent starts empty, or holds a copy of the target when `force` is set
    - Purpose: The last command, and the only one whose target may not exist yet
    - _Leverage: `commands/new.py`, `prompts/new_project.py`, `rendering/`, `tests/commands/test_new.py`, `test_new_marker.py`_
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.1_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python/Typer engineer | Task: Move `new` onto the action layer, including the dry-run handling of a not-yet-existing target from design.md Key decision 1 | Restrictions: output and help byte-identical; the marker file content unchanged; no network or uv calls added | Success: tests/commands/test_new*.py pass unchanged; a direct action test with `dry_run=True` leaves the parent directory empty; log + mark [x]_

  - [x] 1.11 `--dry-run` on the CLI
    - Files: `src/django_octave/commands/_common.py`, every `src/django_octave/commands/*.py` that has an action, `tests/commands/snapshots/`, `tests/commands/test_dry_run_cli.py` (new)
    - Add one shared `DryRunOption` (Typer option, same help text everywhere) and, when set, print the plan: file list and unified diffs (Rich), exit 0, write nothing. A dry run that would fail reports the same error and exit code as a real run. Update the help snapshots deliberately (this is the one intended `--help` change) and note it in the log
    - Purpose: Preview from the terminal
    - _Leverage: `actions/runner.run_action`, existing option definitions_
    - _Requirements: 2.2, 2.3_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python/Typer engineer | Task: Add `--dry-run` to `new` and every `add*` command per Requirement 2.2 | Restrictions: no other `--help` change; the diff output goes to stdout, errors to stderr; do not print scratch paths | Success: tests show no file written, plan printed, same error as a real run for a duplicate model without --force; snapshots updated only by the new option line; log + mark [x]_

  - [x] 1.12 Dry-run equivalence, path leak and timing tests
    - Files: `tests/actions/test_dry_run_equivalence.py` (new), `tests/actions/conftest.py` (new, fixture project)
    - Parametrize over every action: run dry on a fixture project, then for real on a copy; assert identical created/modified lists and diffs, no scratch path in any result or generated file, and the tree unchanged after the dry run. Add a timing test on a 20-app fixture that asserts a dry run under 2 s (marked so it can be skipped on slow runners, with the measured value written to the log)
    - Purpose: Prove Requirement 2.4 for every action and the performance budget
    - _Leverage: `tests/conftest.py`, existing project fixtures in `tests/commands`_
    - _Requirements: 2.1, 2.4_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: QA engineer | Task: Implement design.md 'Integration Testing' dry-run equivalence | Restrictions: tests must not need network; fail loudly if an action has no fixture case; do not weaken the equality to a subset | Success: all 13 actions covered; any embedded absolute path or timestamp that breaks equality is reported in the log and fixed in the generator; log + mark [x]_

- [x] 2.0 Phase B — registry and schema export
  - [x] 2.1 Registry and input schemas
    - Files: `src/django_octave/actions/registry.py` (new), `tests/actions/test_registry.py` (new)
    - `ACTIONS` built by `pkgutil` discovery of `actions/` (skipping `_` modules and non-action modules), `get_action`, `all_actions`, `input_schema(action)` building JSON Schema from the args dataclass (types via `get_type_hints`, descriptions from field metadata, `required` from fields without defaults, `path` excluded, `dry_run` added for write actions)
    - Purpose: The single definition list for MCP and `agent-schema`
    - _Leverage: `commands/cli.import_command_modules` as the discovery pattern_
    - _Requirements: 3.2, 6.2, 8.1_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Implement design.md Component 5 | Restrictions: no pydantic or other new dependency; support `str`, `int`, `bool`, `Path`, enums (StrEnum), `list[str]` and optional types; unsupported types raise at import so a new action cannot silently produce a bad schema | Success: tests assert 13 actions registered, each schema is valid JSON Schema (structure checked without a library here; the jsonschema validation arrives in 2.3), required fields correct, enum values listed; log + mark [x]_

  - [x] 2.2 CLI parity test
    - Files: `tests/actions/test_cli_parity.py` (new)
    - Fail when a registry action has no Typer command, a command has no action, or an option's name, type or default differs from the args dataclass field (ignoring `--path` and `--dry-run` handling)
    - Purpose: Enforce Requirement 8.2 given design.md Key decision 2
    - _Leverage: `typer.main.get_command(app)` introspection, `tests/commands/test_option_probe.py`_
    - _Requirements: 8.1, 8.2_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: QA engineer | Task: Implement the parity test of design.md Key decision 2 | Restrictions: error messages must name the action and the mismatching option; do not change production code to make it pass, report mismatches in the log instead | Success: test passes on current code or each mismatch is fixed in the owning command with a note in the log; log + mark [x]_

  - [x] 2.3 `agent-schema` command
    - Files: `src/django_octave/commands/agent_schema.py` (new), `pyproject.toml` (dev dependency `jsonschema` via `uv add --dev jsonschema`), `tests/commands/test_agent_schema.py` (new)
    - `django-octave agent-schema --format json-schema|openai|anthropic` prints the registry as JSON (shapes in design.md Component 9). One small function per format
    - Purpose: Function-calling definitions for providers and local servers without MCP
    - _Leverage: `actions/registry.py`, `commands/_common.py`_
    - _Requirements: 6.1, 6.2, 6.3, 10.1_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python/Typer engineer | Task: Implement design.md Component 9 | Restrictions: output is valid JSON on stdout only; unknown format is a Typer error; no network | Success: tests validate every input schema with jsonschema, check each format's top-level shape, and that tool names equal the registry; the command appears in `--help` snapshots; log + mark [x]_

- [x] 3.0 Phase C — MCP server
  - [x] 3.1 Fix the MCP SDK version and add the extra
    - Files: `pyproject.toml`, `uv.lock` (dependency change), implementation log
    - Read the current official MCP Python SDK docs and changelog (the v1 and v2 handler APIs differ: decorators versus constructor parameters, `FastMCP` renamed). Choose the version range, add `[project.optional-dependencies] mcp = [...]` and the console script `django-octave-mcp = "django_octave.mcp.server:main"`, and write the exact registration, annotation and structured-output calls into the log. Do a throwaway spike in the scratchpad that lists one tool over stdio
    - Purpose: Remove the one API uncertainty before writing the adapter
    - _Leverage: the SDK docs, `pyproject.toml` existing sections_
    - _Requirements: 3.1_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Verify the MCP SDK API from its official docs and prepare the extra per design.md Key decision 3 | Restrictions: do not guess API names; quote the docs page and version in the log; the base install must not import `mcp`; do not edit the lock file by hand | Success: `uv sync --extra mcp` works, `uv run python -c "import django_octave"` works without the extra, the spike lists a tool, decisions written to the log; log + mark [x]_

  - [x] 3.2 SDK-free tool layer
    - Files: `src/django_octave/mcp/__init__.py`, `config.py`, `tools.py` (new), `src/django_octave/actions/inspect_project.py` and `list_field_types.py` (new, read-only), `tests/mcp/test_tools.py` (new)
    - `McpConfig` (allowed root from `--root` / `DJANGO_OCTAVE_MCP_ROOT`, default cwd), `ToolSpec` list from the registry plus the two read-only tools, `call_tool(name, arguments, config) -> ToolResult` with argument validation, `dry_run` defaulting to true for write tools, annotations per tool, and error mapping (`OctaveError` to `{code, message, hint}`; unexpected exception to a generic error with the traceback sent to the logger). Extract the field type table from `fields/parser.py` into data if it is not one yet
    - Purpose: All tool behaviour, testable without the SDK
    - _Leverage: `actions/registry.py`, `actions/runner.py`, `project/detect.py`, `inspect/model_fields.py`, `fields/parser.py`_
    - _Requirements: 3.2, 3.3, 3.4, 3.5, 3.7, 3.8_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Implement design.md Component 6 (tools, config, read-only tools) | Restrictions: no SDK import in these modules; no Typer or Rich; `force` never defaulted on; paths in results relative to the project root; hints for `force` errors; no subprocess, network or env dump | Success: tests for dry-run default, real write with dry_run=false, path outside root refused, bad name refused before any read, error mapping, unexpected-error redaction, annotation matrix, both read-only tools on a fixture project; log + mark [x]_

  - [x] 3.3 Server adapter and console script
    - Files: `src/django_octave/mcp/server.py` (new), `tests/mcp/test_server_stdio.py` (new)
    - The only module that imports the SDK: register the tools with schemas and annotations, serve over stdio, log to stderr, `main()` parses `--root`, and prints the "install `django-octave[mcp]`" hint to stderr and exits 1 when the SDK is missing. The stdio smoke test starts the server as a subprocess, uses the SDK client to list tools, call `inspect_project` and a dry-run `add_model`, and asserts stdout carried only protocol traffic. Skipped when the extra is absent
    - Purpose: The runnable server
    - _Leverage: `mcp/tools.py`, the SDK calls recorded in task 3.1_
    - _Requirements: 3.1, 3.2, 3.3, 3.6, 3.8_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Implement design.md Component 6 (server) using exactly the SDK calls verified in task 3.1 | Restrictions: nothing but protocol messages on stdout; heavy imports lazy; no Typer or Rich import on the server path | Success: smoke test passes; running the script without the SDK prints the hint and exits 1; start-up time measured and recorded (target under 1 s); log + mark [x]_

- [x] 4.0 Phase D — skill and installer
  - [x] 4.1 Skill content and generated references
    - Files: `src/django_octave/agent_assets/skills/django-octave/SKILL.md` (new), `references/commands.md` and `references/fields.md` (generated), `scripts/sync_agent_assets.py` (new), `tests/agent_assets/test_skill_sync.py` (new)
    - Hand-write `SKILL.md` (frontmatter `name`, `description`; vendor-neutral body: command choice, dry-run first, MCP preferred with `uvx django-octave …` fallback, follow-up steps, `--force` and `.octave.toml`, small-model note marked as a recommendation). A generated block `<!-- generated:commands -->` holds the command table; the sync script writes it and the two reference files from the registry and field table. Read the Agent Skills specification (agentskills.io) for name and description limits before writing the frontmatter
    - Purpose: The provider-neutral skill that cannot drift from the CLI
    - _Leverage: `actions/registry.py`, `fields/parser.py` table, docs/commands/*.md wording_
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 8.3, 10.5_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Technical writer with Python skills | Task: Implement design.md Component 8 (skill part) | Restrictions: no vendor-specific tool names in the body; claims about agents limited to what the spec's provider research states; the sync script has a `--check` mode that exits 1 on any difference | Success: test runs the script in check mode and also asserts every registry command and field type appears in the skill; frontmatter meets the spec limits; log + mark [x]_

  - [x] 4.2 Ship assets in the wheel
    - Files: `tests/agent_assets/test_wheel_contents.py` (new), `pyproject.toml` only if the build needs configuration
    - Build the wheel with uv and assert the skill files and plugin templates are inside. Read package data through `importlib.resources` in the installer, never through `__file__` paths
    - Purpose: The installer can find the skill after `pip install`
    - _Leverage: `uv_build` backend_
    - _Requirements: 4.1, 5.3_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python packaging engineer | Task: Verify packaging per design.md Testing Strategy 'Wheel test' | Restrictions: build into a scratch directory; skip the test when uv is not on PATH | Success: test fails if an asset is missing from the wheel; log + mark [x]_

  - [x] 4.3 Installer core
    - Files: `src/django_octave/agent_install/__init__.py`, `base.py`, `apply.py`, `edits.py` (new), `tests/agent_install/test_edits.py` (new)
    - `PlannedFile`, `InstallOptions`, the three edit modes of design.md Component 7 (`json_key`, `block` for Markdown and TOML, `whole` with a content-hash comment), refusal of invalid JSON/TOML and of a duplicate entry outside the owned block, `tomllib` validation after TOML edits, all-or-nothing apply, and dry-run diffs
    - Purpose: Safe edits of other tools' config files
    - _Leverage: `rollback.rollback_on_error`, `actions/tree.diff_trees`_
    - _Requirements: 5.3, 5.4_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Implement design.md Component 7 (edit modes and apply) | Restrictions: no new dependency; text outside owned blocks is never modified; second run is a no-op; user-level paths written only when passed explicitly | Success: tests for JSON merge keeping other keys, block replace keeping surrounding text, TOML parse check, refusals, idempotency, dry-run diff, rollback on failure; log + mark [x]_

  - [x] 4.4 `agent-install` command, `agents-md` target and shared skill install
    - Files: `src/django_octave/commands/agent_install.py` (new), `src/django_octave/agent_install/targets/__init__.py`, `agents_md.py`, `shared_skill.py` (new), `tests/commands/test_agent_install.py` (new)
    - `django-octave agent-install --target … [--path DIR] [--dry-run] [--force] [--server-command …]`. The `agents-md` target writes the owned `AGENTS.md` block. `shared_skill` installs `.agents/skills/django-octave/` once for every target that uses it
    - Purpose: The command and the shared pieces; provider targets follow
    - _Leverage: `commands/_common.handle_errors`, `agent_install/apply.py`, assets from 4.1_
    - _Requirements: 5.3, 5.4, 5.6_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python/Typer engineer | Task: Implement the command per design.md Component 7 with the targets 'agents-md' and the shared skill | Restrictions: unknown target is a Typer error listing valid names; no write outside the project without `--path`; `--dry-run` writes nothing | Success: tests for dry run, idempotent re-run, user content in AGENTS.md preserved, shared skill reported unchanged on a second target; log + mark [x]_

  - [x] 4.5 Target `claude` and the plugin folder
    - Files: `src/django_octave/agent_install/targets/claude.py` (new), `src/django_octave/agent_assets/plugin/` (templates, new), `scripts/sync_agent_assets.py` (extend), `tests/agent_install/test_claude.py` (new)
    - First read the current Claude Code plugin and skill documentation and record the layout (manifest location, `skills/`, `.mcp.json`) in the log. Then write: `.claude/skills/django-octave/`, the `.mcp.json` entry, and the generated plugin folder in the repo with a check mode in the sync script
    - Purpose: Requirement 5.1
    - _Leverage: tasks 4.1, 4.3, 4.4_
    - _Requirements: 5.1, 5.2_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Implement the claude target after verifying the plugin layout from the official docs | Restrictions: do not assume the layout; cite the docs page and date in the log; do not edit the repo's own `.mcp.json` (spec-workflow) | Success: tests for file contents and idempotency; sync check passes; log + mark [x]_

  - [x] 4.6 Target `codex`
    - Files: `src/django_octave/agent_install/targets/codex.py` (new), `tests/agent_install/test_codex.py` (new)
    - Owned block `[mcp_servers.django-octave]` in project `.codex/config.toml` with `command`, `args`; print the trust notice; user-level `~/.codex/config.toml` only with `--path`; shared skill and `AGENTS.md` block
    - Purpose: Requirement 5.10
    - _Leverage: tasks 4.3, 4.4_
    - _Requirements: 5.2, 5.6, 5.10_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Implement the codex target per the provider table in requirements.md | Restrictions: re-check the Codex MCP page for the table and key names before coding and note the date in the log; resulting TOML must parse with tomllib | Success: tests for block creation, update, refusal on a duplicate table, trust notice printed; log + mark [x]_

  - [x] 4.7 Target `cursor`
    - Files: `src/django_octave/agent_install/targets/cursor.py` (new), `tests/agent_install/test_cursor.py` (new)
    - `.cursor/mcp.json` entry (`mcpServers`, `type: "stdio"`, `command`, `args`), `.cursor/rules/django-octave.mdc` with `description`/`globs`/`alwaysApply` frontmatter, and the `AGENTS.md` block. No `SKILL.md`
    - Purpose: Requirement 5.7
    - _Leverage: tasks 4.3, 4.4_
    - _Requirements: 5.2, 5.7_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Implement the cursor target per requirements.md 5.7 | Restrictions: the rule is a `.mdc` file (plain `.md` is ignored by Cursor); do not install a skill folder; the rule text is generated from the skill's command table | Success: tests for the three files, merge into an existing `mcp.json`, idempotency; log + mark [x]_

  - [x] 4.8 Target `copilot`
    - Files: `src/django_octave/agent_install/targets/copilot.py` (new), `tests/agent_install/test_copilot.py` (new)
    - Workspace `.mcp.json` (`mcpServers`, `type: "stdio"`) or `~/.copilot/mcp-config.json` with `--path`; never `.vscode/mcp.json`; print the experimental-setting notice; shared skill; `.github/copilot-instructions.md` owned block
    - Purpose: Requirement 5.8
    - _Leverage: tasks 4.3, 4.4_
    - _Requirements: 5.2, 5.6, 5.8_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Implement the copilot target per requirements.md 5.8 | Restrictions: re-read the VS Code MCP configuration page first and log the date, since the location changed recently; fields limited to those documented for the portable format | Success: tests for file contents, notice, refusal to touch `.vscode/mcp.json`; log + mark [x]_

  - [x] 4.9 Target `devin` (alias `windsurf`)
    - Files: `src/django_octave/agent_install/targets/devin.py` (new), `tests/agent_install/test_devin.py` (new)
    - `.devin/mcp_config.json` entry (`mcpServers`, `command`, `args`), shared skill, `AGENTS.md` block; `--target windsurf` resolves to `devin` with a one-line note
    - Purpose: Requirement 5.9
    - _Leverage: tasks 4.3, 4.4_
    - _Requirements: 5.2, 5.6, 5.9_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Implement the devin target per requirements.md 5.9 | Restrictions: re-check docs.devin.ai MCP configuration before coding and log the date; do not write legacy `.windsurf/` paths | Success: tests for file contents, alias resolution, idempotency; log + mark [x]_

  - [x] 4.10 Target `vibe`
    - Files: `src/django_octave/agent_install/targets/vibe.py` (new), `tests/agent_install/test_vibe.py` (new)
    - Print the `[[mcp_servers]]` snippet (`name`, `transport = "stdio"`, `command`, `args`) for `~/.vibe/config.toml`; write it as an owned block only with `--path`; shared skill; `AGENTS.md` block; optional plugin `mcp.json` with the exact `$schema`
    - Purpose: Requirements 9.1 to 9.5
    - _Leverage: tasks 4.3, 4.4_
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Implement the vibe target per requirements.md Requirement 9 | Restrictions: re-read docs.mistral.ai/vibe MCP servers and plugins pages first and log the date; the plugin `mcp.json` has only `$schema` and `mcpServers`; the `$schema` URL is copied from the docs, not typed from memory | Success: tests for snippet, block write with `--path`, plugin file validity rules, `enable_mcp` note in output; log + mark [x]_

  - [x] 4.11 Target `lmstudio`
    - Files: `src/django_octave/agent_install/targets/lmstudio.py` (new), `tests/agent_install/test_lmstudio.py` (new)
    - Print the `mcp.json` server entries only (the content inside `"mcpServers": { … }`), the in-app route, and the `lmstudio://add_mcp?name=…&config=<base64 JSON of the bare server object>` deeplink; write a file only with `--path`
    - Purpose: Requirements 10.2 to 10.4
    - _Leverage: tasks 4.3, 4.4_
    - _Requirements: 10.2, 10.3, 10.4, 10.5, 10.6_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Python engineer | Task: Implement the lmstudio target per requirements.md Requirement 10 | Restrictions: the docs show no stdio example, so the stdio form (`command`, `args`) follows the Cursor notation and is flagged in the output as 'confirm in LM Studio' until the manual check of task 5.2 has been done; the printed notes state the version and settings facts from requirements.md 10.3 | Success: tests for snippet, deeplink round-trip (base64 decodes to the bare server object), no file written without `--path`; log + mark [x]_

- [x] 5.0 Phase E — documentation and final checks
  - [x] 5.1 Docs
    - Files: `docs/agents/index.md` and one page per target (new), `mkdocs.yml` (nav), `README.md` (one line)
    - Explain skill versus MCP versus schema export, the dry-run-first workflow, the security model (allowed root, `force`), and a setup section per target with the verified paths and the date of the vendor docs each was checked against (Requirement 5.5). State the best-effort meaning of "unchanged"
    - Purpose: Requirement 7
    - _Leverage: `docs/commands/*.md` style, requirements.md provider research table_
    - _Requirements: 5.5, 7.1, 7.2, 7.3, 10.3_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Technical writer | Task: Write the agent docs per Requirement 7 | Restrictions: every vendor-specific statement traces to the provider research table or a log entry from tasks 4.5 to 4.11; `mkdocs build --strict` must pass; no claims about Ollama, llama.cpp or other runners beyond what the spec says | Success: docs build clean, README links the page; log + mark [x]_

  - [x] 5.2 Manual client checks
    - Files: `docs/agents/verification.md` (new)
    - With the user, try the generated configs in the clients that are practical (LM Studio for the stdio form, Vibe, Codex) and record client version, date, config used and the result. Anything that fails goes back into the matching target task
    - Purpose: Requirements: non-Claude client check; Requirement 10.6
    - _Leverage: the targets from 4.5 to 4.11_
    - _Requirements: 10.6_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: Release engineer | Task: Run and record manual checks per design.md Testing Strategy 'End-to-End Testing' | Restrictions: this needs the user's machine and installed clients: ask which are available before starting; never mark a client as verified without a recorded result; do not store keys or tokens in the file | Success: each checked client has version, date and result; unverified ones are listed as unverified; log + mark [x]_

  - [x] 5.3 Final verification and housekeeping
    - Files: `docs/roadmap.md`, `tests/e2e/` (one MCP e2e), implementation logs
    - Run the full suite, `ruff check`, `ruff format --check`, `mkdocs build --strict`, the e2e MCP test (generate a project, `add_model` with `dry_run=false` through the client, run the project's tests), and `diff -r` of a freshly generated project against the task 1.1 reference tree (expected: identical). Add a roadmap entry. Do not bump the version or commit unless asked
    - Purpose: Close the spec
    - _Leverage: baselines from 1.1, `tests/e2e`_
    - _Requirements: 1.3, 2.4, 3.2, 8.1, 8.2, 8.3_
    - _Prompt: Implement the task for spec agent-integration, first run spec-workflow-guide to get the workflow guide then implement the task: Role: QA engineer | Task: Final verification per design.md 'Testing Strategy' | Restrictions: report any failing check with its output instead of adjusting tests; no version bump; no commit | Success: all checks green or the failures are reported with output; the diff -r result is in the log; log + mark [x]_
