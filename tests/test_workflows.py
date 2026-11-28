"""Structural checks for the GitHub workflows (pinned actions, least privilege, release gate)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
PIN_COMMENT = re.compile(r"@[0-9a-f]{40}\s+#\s*v\d")


def _load(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _triggers(data: dict[str, Any]) -> dict[str, Any]:
    # PyYAML (YAML 1.1) reads the key `on` as the boolean True.
    triggers = data.get("on", data.get(True))
    assert isinstance(triggers, dict)
    return triggers


def _uses(data: dict[str, Any]) -> list[str]:
    found: list[str] = []
    for job in data["jobs"].values():
        if "uses" in job:
            found.append(job["uses"])
        found.extend(step["uses"] for step in job.get("steps", []) if "uses" in step)
    return found


def test_workflows_exist() -> None:
    names = {p.name for p in WORKFLOWS}

    assert {"ci.yml", "release.yml", "docs.yml"} <= names


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_every_external_action_is_pinned_to_a_commit_sha(path: Path) -> None:
    for ref in _uses(_load(path)):
        if ref.startswith("./"):
            continue
        assert PINNED.match(ref), (
            f"{path.name}: {ref} is not pinned to a 40-character SHA"
        )


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_every_pin_names_its_version_in_a_comment(path: Path) -> None:
    for line in path.read_text(encoding="utf-8").splitlines():
        if "uses:" in line and "uses: ./" not in line:
            assert PIN_COMMENT.search(line), (
                f"{path.name}: missing '# vX' comment: {line.strip()}"
            )


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_workflows_start_with_no_permissions(path: Path) -> None:
    assert _load(path).get("permissions") == {}


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_workflows_never_use_pull_request_target(path: Path) -> None:
    assert "pull_request_target" not in _triggers(_load(path))


def test_ci_runs_lint_tests_and_docs_on_pull_requests() -> None:
    data = _load(ROOT / ".github" / "workflows" / "ci.yml")
    triggers = _triggers(data)
    steps = " ".join(s.get("run", "") for s in data["jobs"]["test"]["steps"])

    assert "pull_request" in triggers
    assert "workflow_call" in triggers
    assert "ruff check" in steps
    assert "pytest" in steps
    assert "mkdocs build --strict" in steps


def test_ci_end_to_end_job_skips_pull_requests_and_runs_both_suites() -> None:
    e2e = _load(ROOT / ".github" / "workflows" / "ci.yml")["jobs"]["e2e"]

    assert e2e["if"] == "github.event_name != 'pull_request'"
    assert e2e["env"] == {"OCTAVE_E2E": "1", "OCTAVE_E2E_DOCKER": "1"}


def test_ci_uses_read_only_permissions_and_no_secrets() -> None:
    path = ROOT / ".github" / "workflows" / "ci.yml"

    for name, job in _load(path)["jobs"].items():
        assert job["permissions"] == {"contents": "read"}, name
    assert "secrets." not in path.read_text(encoding="utf-8")


def test_release_is_gated_on_the_ci_workflow() -> None:
    jobs = _load(ROOT / ".github" / "workflows" / "release.yml")["jobs"]

    assert jobs["verify"]["uses"] == "./.github/workflows/ci.yml"
    assert jobs["verify"]["permissions"] == {"contents": "read"}
    needs = jobs["release"]["needs"]
    assert "verify" in ([needs] if isinstance(needs, str) else needs)


def test_dependabot_keeps_github_actions_current() -> None:
    data = yaml.safe_load(
        (ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    )

    ecosystems = {u["package-ecosystem"]: u for u in data["updates"]}
    assert ecosystems["github-actions"]["directory"] == "/"


def test_audit_runs_weekly_on_dependency_changes_and_on_demand() -> None:
    triggers = _triggers(_load(ROOT / ".github" / "workflows" / "audit.yml"))

    assert triggers["schedule"] == [{"cron": "17 5 * * 1"}]
    assert triggers["pull_request"]["paths"] == ["uv.lock", "pyproject.toml"]
    assert "workflow_dispatch" in triggers


def test_audit_job_audits_the_locked_dependencies_with_read_only_access() -> None:
    data = _load(ROOT / ".github" / "workflows" / "audit.yml")
    job = data["jobs"]["uv-audit"]
    commands = [step["run"] for step in job["steps"] if "run" in step]

    assert commands == ["uv audit --locked"]
    assert job["permissions"] == {"contents": "read"}
    assert "secrets." not in (ROOT / ".github" / "workflows" / "audit.yml").read_text(
        encoding="utf-8"
    )


def test_audit_is_not_part_of_the_release_gate() -> None:
    for name in ("ci.yml", "release.yml"):
        text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
        assert "uv audit" not in text, f"{name} must not depend on the dependency audit"
        assert "audit.yml" not in text, name


DOCS = ROOT / ".github" / "workflows" / "docs.yml"
SAMPLE_TAGS = (
    "v0.4.0",
    "v10.20.30",
    "v0.5.0rc1",
    "v0.5.0a2",
    "v0.5.0b3",
    "v1.0",
    "master",
)


def _resolve_script(data: dict[str, Any]) -> str:
    return data["jobs"]["resolve"]["steps"][0]["run"]


def _docs_final_tag_regex() -> re.Pattern[str]:
    match = re.search(r"FINAL='([^']+)'", _resolve_script(_load(DOCS)))
    assert match, "resolve has no FINAL tag pattern"
    return re.compile(match.group(1))


def test_docs_deploy_starts_from_the_release_workflow_not_from_release_published() -> (
    None
):
    triggers = _triggers(_load(DOCS))

    assert triggers["workflow_run"] == {
        "workflows": ["Release"],
        "types": ["completed"],
    }
    assert "release" not in triggers  # a GITHUB_TOKEN release never starts a workflow
    assert {"push", "pull_request"} <= set(triggers)
    assert triggers["workflow_dispatch"]["inputs"]["tag"]["required"] is True


def test_docs_resolve_deploys_only_after_a_successful_release_of_a_final_tag() -> None:
    script = _resolve_script(_load(DOCS))

    assert '"$CONCLUSION" != "success"' in script
    assert "FINAL=" in script
    assert "deploy=false" in script
    assert "deploy=true" in script


def test_docs_resolve_takes_untrusted_values_only_through_env() -> None:
    step = _load(DOCS)["jobs"]["resolve"]["steps"][0]

    assert "${{" not in step["run"]
    assert {"RUN_TAG", "RUN_SHA", "INPUT_TAG", "CONCLUSION"} <= set(step["env"])


def test_docs_build_checks_out_what_resolve_picked_and_deploy_waits_for_it() -> None:
    jobs = _load(DOCS)["jobs"]
    checkout = next(
        s for s in jobs["build"]["steps"] if "checkout" in s.get("uses", "")
    )
    upload = next(
        s for s in jobs["build"]["steps"] if "upload-pages" in s.get("uses", "")
    )

    assert "needs.resolve.outputs.ref" in checkout["with"]["ref"]
    assert jobs["build"]["needs"] == "resolve"
    assert upload["if"] == "needs.resolve.outputs.deploy == 'true'"
    assert jobs["deploy"]["if"] == "needs.resolve.outputs.deploy == 'true'"
    assert set(jobs["deploy"]["needs"]) == {"resolve", "build"}


def test_docs_only_the_deploy_job_can_write_pages() -> None:
    jobs = _load(DOCS)["jobs"]

    assert jobs["deploy"]["permissions"] == {"pages": "write", "id-token": "write"}
    assert "permissions" not in jobs["build"]
    assert "permissions" not in jobs["resolve"]


def test_docs_final_tag_pattern_matches_the_final_tags_of_the_release_workflow() -> (
    None
):
    tags = _triggers(_load(ROOT / ".github" / "workflows" / "release.yml"))["push"][
        "tags"
    ]
    final_glob = tags[0]  # the plain version tag; the others are rc / alpha / beta
    glob = re.compile(final_glob.replace(".", r"\."))
    docs = _docs_final_tag_regex()

    for tag in SAMPLE_TAGS:
        assert bool(docs.fullmatch(tag)) == bool(glob.fullmatch(tag)), tag
    assert not docs.fullmatch("v0.5.0rc1")
