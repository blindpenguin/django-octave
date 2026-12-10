"""The text of the post-create summary, free of any terminal library."""

from __future__ import annotations

from django_octave.options import DatabaseChoice
from django_octave.rendering.context import ProjectContext

_SERVER_NAMES = {
    DatabaseChoice.POSTGRES: "PostgreSQL",
    DatabaseChoice.MARIADB: "MariaDB",
}


def next_steps_markdown(ctx: ProjectContext, location: str) -> str:
    """The Markdown after the title: where the project is and what to run next.

    ``location`` is the project directory as it should read (the action passes the
    ``{project_root}`` placeholder, so a dry run never shows its scratch path).
    """
    server = _SERVER_NAMES.get(ctx.database)
    setup = ["cp .env.example .env"]
    intro = "Copy env and migrate:"
    if server and ctx.use_docker:
        intro = "Copy env, start the database and migrate:"
        setup.append("docker compose up -d db")
    elif server:
        intro = (
            f"Start your {server} server (see `DATABASE_URL` in `.env.example`), "
            "then copy env and migrate:"
        )
    setup += [
        "uv run python manage.py migrate",
        "uv run python manage.py createsuperuser",
    ]
    lines = [
        f"Location: `{location}`",
        "",
        "## Next steps",
        "",
        f"```bash\ncd {location}\nuv sync\n```",
        "",
        intro,
        "",
        "```bash\n" + "\n".join(setup) + "\n```",
        "",
    ]
    if ctx.use_docker:
        lines.extend(
            [
                "### Docker (dev)",
                "",
                "```bash\ndocker compose up --build\n```",
                "",
                "Run management commands in the `web` container, from a second terminal:",
                "",
                "```bash\ndocker compose exec web uv run python manage.py migrate\n"
                "docker compose exec web uv run python manage.py createsuperuser\n```",
                "",
                "### Docker (prod-oriented)",
                "",
                "```bash\nuv lock   # commit uv.lock for reproducible image builds\n"
                "docker compose -f docker-compose.prod.yml up --build\n```",
                "",
                "Set `DJANGO_ALLOWED_HOSTS` and a real `DJANGO_SECRET_KEY` in `.env` first: "
                "prod settings refuse to start without them.",
                "",
            ]
        )
    else:
        lines.extend(
            [
                "Run the API:",
                "",
                "```bash\nuv run python manage.py runserver\n```",
                "",
            ]
        )
    lines.append("OpenAPI UI (after server is up): `/api/schema/swagger-ui/`")
    return "\n".join(lines)
