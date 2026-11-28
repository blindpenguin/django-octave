"""Post-generation next-step output."""

from __future__ import annotations

from rich.console import Console
from rich.markdown import Markdown

from django_octave.rendering.context import ProjectContext
from django_octave.rendering.next_steps import next_steps_markdown

console = Console()


def print_next_steps(ctx: ProjectContext) -> None:
    body = next_steps_markdown(ctx, str(ctx.target_dir))
    console.print(Markdown(f"# Created `{ctx.project_slug}`\n\n{body}\n"))
