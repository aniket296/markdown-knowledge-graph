"""Cross-platform Markdown vault file operations, daily notes, and demo vault seeding."""

from __future__ import annotations

import datetime as _dt
import re
from pathlib import Path

_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize_filename(title: str) -> str:
    """Convert an arbitrary note title into a safe Windows/POSIX filename stem."""
    cleaned = _INVALID_FILENAME_CHARS.sub(" ", title.strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned or "Untitled Note"


def read_markdown_file(file_path: str) -> str:
    """Read a UTF-8 Markdown file from disk safely."""
    path = Path(file_path)
    return path.read_text(encoding="utf-8", errors="replace")


def write_markdown_file(file_path: str, content: str) -> None:
    """Write UTF-8 Markdown content to disk, ensuring parent directories exist."""
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def create_note_file(
    vault_dir: str,
    title: str,
    subfolder: str = "",
    initial_body: str = "",
    tags: list[str] | None = None,
) -> str:
    """Create a new Markdown note with clean YAML frontmatter and a title heading."""
    vault_path = Path(vault_dir)
    target_dir = vault_path / subfolder if subfolder.strip() else vault_path
    target_dir.mkdir(parents=True, exist_ok=True)

    safe_stem = sanitize_filename(title)
    note_path = target_dir / f"{safe_stem}.md"

    # Avoid overwriting an existing file with the same name
    counter = 2
    while note_path.exists():
        note_path = target_dir / f"{safe_stem} {counter}.md"
        counter += 1

    today = _dt.date.today().isoformat()
    tag_list = tags or []
    tag_yaml = "[" + ", ".join(tag_list) + "]" if tag_list else "[]"
    display_title = title.strip() or safe_stem
    escaped_title = display_title.replace('"', '\\"')

    frontmatter = (
        "---\n"
        f'title: "{escaped_title}"\n'
        f"created: {today}\n"
        f"tags: {tag_yaml}\n"
        "aliases: []\n"
        "---\n\n"
        f"# {display_title}\n\n"
    )
    body = initial_body.lstrip("\n") if initial_body else ""
    write_markdown_file(str(note_path), frontmatter + body)
    return str(note_path)


def create_or_open_daily_note(
    vault_dir: str,
    daily_subdir: str = "Daily",
    date_obj: _dt.date | None = None,
) -> str:
    """Create today's Daily Note (YYYY-MM-DD.md) if absent and return its file path."""
    target_date = date_obj or _dt.date.today()
    iso_date = target_date.isoformat()
    weekday = target_date.strftime("%A, %B %d, %Y")

    daily_dir = Path(vault_dir) / (daily_subdir.strip() or "Daily")
    daily_dir.mkdir(parents=True, exist_ok=True)
    daily_path = daily_dir / f"{iso_date}.md"

    if not daily_path.exists():
        template = (
            "---\n"
            f'title: "{iso_date}"\n'
            f"created: {iso_date}\n"
            "tags: [daily, journal]\n"
            "aliases: []\n"
            "---\n\n"
            f"# {iso_date} — {weekday}\n\n"
            "## Focus\n"
            "- Define the top outcome for today.\n\n"
            "## Tasks\n"
            "- [ ] Review open notes and backlinks\n"
            "- [ ] Capture key insights and link related concepts\n\n"
            "## Notes\n"
            "- Connected to [[Home]] #daily\n"
        )
        write_markdown_file(str(daily_path), template)

    return str(daily_path)


def create_demo_vault(target_dir: str) -> str:
    """Populate a rich 7-note interconnected starter knowledge vault."""
    root = Path(target_dir)
    root.mkdir(parents=True, exist_ok=True)

    demo_files: dict[str, str] = {
        "Home.md": (
            "---\n"
            'title: "Home"\n'
            "tags: [moc, index, pkm]\n"
            'aliases: ["Vault Home", "Index"]\n'
            "---\n\n"
            "# Home — Knowledge Studio\n\n"
            "Welcome to your offline-first Markdown Knowledge Base. Use `Ctrl+K` to jump\n"
            "between notes, or click any node in the interactive graph.\n\n"
            "## Core Areas\n"
            "- [[Systems Architecture]] — Designing modular, resilient desktop software.\n"
            "- [[Graph Theory]] — Force-directed layouts and network centrality.\n"
            "- [[Python Packaging]] — Shipping standalone Windows `.exe` apps.\n"
            "- [[Personal Knowledge Management|PKM Principles]] — Evergreen notes & backlinks.\n"
            "- [[Reading List]] — Books and papers shaping this vault.\n\n"
            "## Open Questions\n"
            "- Explore [[Future Research]] (click this ghost node on the graph to create it!).\n\n"
            "#evergreen #dashboard\n"
        ),
        "Architecture/Systems Architecture.md": (
            "---\n"
            'title: "Systems Architecture"\n'
            "tags: [architecture, engineering]\n"
            'aliases: ["System Design"]\n'
            "---\n\n"
            "# Systems Architecture\n\n"
            "A clean desktop PKM application separates domain models, core indexing/graph\n"
            "engines, and UI components.\n\n"
            "## Key Principles\n"
            "- Plain-text local storage guarantees zero cloud lock-in (see [[Personal Knowledge Management]]).\n"
            "- Real-time graph visualization builds directly on [[Graph Theory#Force-Directed Layouts]].\n"
            "- Distribution on Windows relies on [[Python Packaging]].\n\n"
            "Note: We should also revisit Reading List items on distributed systems soon.\n\n"
            "Return to [[Home]]. #design #offline-first\n"
        ),
        "Research/Graph Theory.md": (
            "---\n"
            'title: "Graph Theory"\n'
            "tags: [math, graphs, algorithms]\n"
            'aliases: ["Network Science"]\n'
            "---\n\n"
            "# Graph Theory\n\n"
            "Knowledge graphs model notes as vertices and `[[WikiLinks]]` as directed edges.\n\n"
            "## Force-Directed Layouts\n"
            "The Fruchterman-Reingold algorithm balances:\n"
            "1. **Repulsive forces** between all pairs of nodes.\n"
            "2. **Attractive spring forces** along connected edges.\n"
            "3. **Center gravity** to keep isolated orphan notes inside the viewport.\n\n"
            "## Connections\n"
            "- Applied inside [[Systems Architecture]] to render the live canvas.\n"
            "- Supports discovery in [[Personal Knowledge Management]].\n"
            "- Next exploration: [[Future Research]].\n\n"
            "Back to [[Home]]. #visualization\n"
        ),
        "Engineering/Python Packaging.md": (
            "---\n"
            'title: "Python Packaging"\n'
            "tags: [python, windows, devops]\n"
            'aliases: ["PyInstaller Guide"]\n'
            "---\n\n"
            "# Python Packaging\n\n"
            "Shipping a native Windows desktop app involves:\n"
            "- Deterministic dependency pinning in `requirements.txt` and `pyproject.toml`.\n"
            "- Bundling assets via PyInstaller into a single `.exe`.\n"
            "- Wrapping the executable with an Inno Setup installer.\n\n"
            "## Related Notes\n"
            "- Part of [[Systems Architecture]].\n"
            "- Referenced from [[Home]].\n"
            "- See also Graph Theory for our pure-Python zero-C-extension layout solver.\n\n"
            "#packaging #release\n"
        ),
        "PKM/Personal Knowledge Management.md": (
            "---\n"
            'title: "Personal Knowledge Management"\n'
            "tags: [pkm, productivity, evergreen]\n"
            'aliases: ["PKM", "Zettelkasten"]\n'
            "---\n\n"
            "# Personal Knowledge Management\n\n"
            "Effective PKM turns fleeting notes into an associative web of durable ideas.\n\n"
            "## Core Habits\n"
            "- Link ideas densely using `[[WikiLinks]]` rather than rigid folder silos.\n"
            "- Review **Backlinks** and **Unlinked Mentions** to surface hidden connections.\n"
            "- Capture daily reflections and connect them back to [[Home]].\n\n"
            "## Further Reading\n"
            "- Curated references live in [[Reading List]].\n"
            "- Structural foundations in [[Graph Theory]].\n\n"
            "#knowledge-graph\n"
        ),
        "References/Reading List.md": (
            "---\n"
            'title: "Reading List"\n'
            "tags: [books, references]\n"
            'aliases: ["Books"]\n'
            "---\n\n"
            "# Reading List\n\n"
            "1. *How to Take Smart Notes* — Sönke Ahrens ([[Personal Knowledge Management]])\n"
            "2. *Designing Data-Intensive Applications* — Martin Kleppmann ([[Systems Architecture]])\n"
            "3. *Graph Drawing by Force-Directed Placement* — Fruchterman & Reingold ([[Graph Theory]])\n\n"
            "Check [[Home]] for the main vault index. #reading\n"
        ),
        "Scratchpad.md": (
            "---\n"
            'title: "Scratchpad"\n'
            "tags: [inbox, draft]\n"
            "aliases: []\n"
            "---\n\n"
            "# Scratchpad\n\n"
            "This is an intentionally unlinked **orphan note** (0 incoming and 0 outgoing links).\n"
            "Open the **Health** tab in the left sidebar to spot orphan notes and connect them\n"
            "into your knowledge graph.\n\n"
            "Unlinked mention idea: check Systems Architecture patterns later.\n\n"
            "#orphan-demo\n"
        ),
    }

    for rel_path, content in demo_files.items():
        full_path = root / rel_path
        write_markdown_file(str(full_path), content)

    return str(root.resolve())
