"""The doctor's report as text for a terminal."""

from __future__ import annotations

from rich.console import Console
from rich.markup import escape

from django_octave.doctor.findings import NOTE, Finding, Report, Severity

_STYLE = {
    Severity.ERROR: "bold red",
    Severity.WARNING: "yellow",
    Severity.INFO: "cyan",
}


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def summary_line(report: Report) -> str:
    counts = report.summary
    return ", ".join(
        [
            _plural(counts["error"], "error"),
            _plural(counts["warning"], "warning"),
            f"{counts['info']} info",
        ]
    )


def _print_finding(console: Console, finding: Finding) -> None:
    style = _STYLE[finding.severity]
    console.print(
        f"  [{style}]{finding.severity.value:<7}[/{style}] "
        f"{escape(finding.code)}  [dim]{escape(finding.path)}[/dim]"
    )
    console.print(f"          {escape(finding.message)}")
    console.print(f"          [dim]→ {escape(finding.hint)}[/dim]")


def print_report(report: Report, console: Console) -> None:
    """Print the findings by area (errors first within an area), the summary and the limits."""
    if not report.findings:
        console.print("[green]No findings.[/green]")
    area = None
    rank = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}
    for finding in sorted(
        report.findings, key=lambda f: (_area_index(f), rank[f.severity])
    ):
        if finding.area != area:
            area = finding.area
            console.print(f"\n[bold]{area}[/bold]")
        _print_finding(console, finding)
    console.print()
    verdict = "[green]ok[/green]" if report.ok else "[red]problems found[/red]"
    console.print(f"{verdict}: {summary_line(report)}")
    console.print(f"[dim]{escape(NOTE)}[/dim]")


def _area_index(finding: Finding) -> int:
    from django_octave.doctor.catalog import AREAS

    return AREAS.index(finding.area) if finding.area in AREAS else len(AREAS)
