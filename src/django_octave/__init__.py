"""django-octave — opinionated Django REST API project generator."""

__all__ = ["main"]


def main() -> None:
    """Console-script entry point.

    The CLI (and with it Typer and Rich) is imported only when it runs, so the rest of
    the package, such as the MCP server, can be imported without them.
    """
    from django_octave.cli import main as run

    run()
