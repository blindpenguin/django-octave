# Previewing changes

Every command that writes files accepts `--dry-run`: it shows what it **would** do and writes nothing.

```bash
uv run django-octave add-model blog Post --fields title:char:max=200 --dry-run
uv run django-octave new myapi -d sqlite --no-docker --no-multitenancy --no-frontend --dry-run
```

The output lists the files that would be created, modified or deleted (and files that would be rewritten without a change). Modified and deleted files come with a diff. Files that would be created show their size (`+12 lines`) instead of their full content, because `new` creates dozens of files; the MCP tools return every diff in full.

## How it works

A preview is the real run on a temporary copy of your project (without `.git`, `.venv`, `node_modules` and similar folders), compared with the original and then thrown away. So the preview matches what a real run does, a preview that would fail fails with the same message, and your files are never touched. Next steps are not shown for a preview.

The same preview is what [AI agents](../agents/index.md) get by default: the MCP tools preview unless called with `dry_run=false`.
