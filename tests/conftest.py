"""Shared pytest fixtures creating a realistic multi-folder Markdown knowledge vault."""

from __future__ import annotations

from pathlib import Path
import pytest

from src.core.graph_engine import build_vault_graph
from src.core.vault_indexer import index_vault
from src.models.graph_model import VaultGraph
from src.models.note_model import NoteDocument


@pytest.fixture()
def sample_vault_dir(tmp_path: Path) -> Path:
    """Create a multi-folder temporary vault exercising links, aliases, tags, ghosts, and orphans."""
    vault = tmp_path / "vault"
    (vault / "concepts").mkdir(parents=True)
    (vault / "projects").mkdir(parents=True)
    (vault / ".git").mkdir(parents=True)

    # Hidden directory file that MUST be ignored by index_vault
    (vault / ".git" / "ignored.md").write_text("# Should Not Be Indexed\n", encoding="utf-8")

    (vault / "Index.md").write_text(
        "---\n"
        'title: "Index"\n'
        "tags: [moc, '#Overview']\n"
        'aliases: ["Home Page"]\n'
        "---\n\n"
        "# Index\n\n"
        "Start with [[Alpha Note|Alpha Display]] and [[Beta Note#Deep Dive]].\n"
        "Also explore [[Ghost Target]] later.\n\n"
        "```python\n"
        "#not_a_tag_in_code\n"
        "link = '[[Code Fake Link]]'\n"
        "```\n\n"
        "Inline tags: #knowledge #pkm/core\n",
        encoding="utf-8",
    )

    (vault / "concepts" / "Alpha Note.md").write_text(
        "---\n"
        'title: "Alpha Note"\n'
        "tags: [concept, math]\n"
        'aliases: ["AlphaConcept"]\n'
        "---\n\n"
        "# Alpha Note\n\n"
        "Connects back to [[Home Page]] and forward to [[Gamma Note]].\n"
        "Plain mention of Beta Note without brackets.\n"
        "#evergreen\n",
        encoding="utf-8",
    )

    (vault / "concepts" / "Beta Note.md").write_text(
        "---\n"
        'title: "Beta Note"\n'
        "tags: [concept, engineering]\n"
        "aliases: []\n"
        "---\n\n"
        "# Beta Note\n\n"
        "## Deep Dive\n"
        "References [[AlphaConcept]] via alias.\n"
        "Also mentions Index casually in prose.\n",
        encoding="utf-8",
    )

    (vault / "projects" / "Gamma Note.md").write_text(
        "---\n"
        'title: "Gamma Note"\n'
        "tags: [project]\n"
        "aliases: []\n"
        "---\n\n"
        "# Gamma Note\n\n"
        "Two hops away from Index via [[Alpha Note]].\n",
        encoding="utf-8",
    )

    (vault / "Orphan Note.md").write_text(
        "---\n"
        'title: "Orphan Note"\n'
        "tags: [draft]\n"
        "---\n\n"
        "# Orphan Note\n\n"
        "Completely isolated note with zero incoming or outgoing WikiLinks.\n",
        encoding="utf-8",
    )

    return vault


@pytest.fixture()
def sample_notes(sample_vault_dir: Path) -> dict[str, NoteDocument]:
    """Return indexed NoteDocument dictionary for sample_vault_dir."""
    return index_vault(str(sample_vault_dir))


@pytest.fixture()
def sample_graph(sample_notes: dict[str, NoteDocument]) -> VaultGraph:
    """Return built VaultGraph for sample_notes."""
    return build_vault_graph(sample_notes)
