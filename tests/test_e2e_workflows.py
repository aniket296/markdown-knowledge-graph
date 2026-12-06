"""Full-stack End-to-End (E2E) GUI-to-disk workflow & regression tests."""

from __future__ import annotations

from contextlib import contextmanager
import datetime as _dt
from pathlib import Path
import tkinter as tk
from types import SimpleNamespace
from typing import Iterator

import pytest

from src.gui.app import KnowledgeGraphApp
from src.utils.file_ops import create_demo_vault, read_markdown_file


@pytest.fixture(scope="module")
def e2e_tk_root() -> Iterator[tk.Tk]:
    """Single withdrawn Tk root shared across E2E tests for clean Tcl lifecycle."""
    root = tk.Tk()
    root.withdraw()
    try:
        yield root
    finally:
        try:
            root.update_idletasks()
            root.destroy()
        except tk.TclError:
            pass


@contextmanager
def launch_isolated_app(
    tk_root: tk.Tk,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[tuple[KnowledgeGraphApp, Path]]:
    """Boot KnowledgeGraphApp in a withdrawn Toplevel pointing to an isolated temp demo vault."""
    demo_dir = tmp_path / "isolated_demo_vault"
    monkeypatch.setattr("src.gui.app.get_last_vault_path", lambda: None)
    monkeypatch.setattr("src.gui.app.set_last_vault_path", lambda _p: None)
    monkeypatch.setattr("src.gui.app.get_default_demo_vault_dir", lambda: demo_dir)

    win = tk.Toplevel(tk_root)
    win.withdraw()
    app = KnowledgeGraphApp(win)  # type: ignore[arg-type]
    try:
        yield app, demo_dir
    finally:
        try:
            app.editor._cancel_debounce()
            win.destroy()
            tk_root.update_idletasks()
        except tk.TclError:
            pass


def test_e2e_first_launch_demo_vault_boot(
    e2e_tk_root: tk.Tk,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with launch_isolated_app(e2e_tk_root, tmp_path, monkeypatch) as (app, demo_dir):
        app.load_initial_vault()
        e2e_tk_root.update_idletasks()

        assert demo_dir.is_dir()
        assert len(app.notes) == 7
        assert app.active_note_id == "home"
        assert len(app.sidebar._note_to_tree_item) == 7
        assert len(app.graph_canvas.canvas.find_all()) > 10

        stats_text = app.stats_var.get()
        assert "Notes: 7" in stats_text
        assert "Ghosts: 1" in stats_text
        assert "Orphans: 1" in stats_text
        assert "Hub: Home" in stats_text


def test_e2e_create_edit_wikilink_and_live_graph_sync(
    e2e_tk_root: tk.Tk,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with launch_isolated_app(e2e_tk_root, tmp_path, monkeypatch) as (app, demo_dir):
        app.load_initial_vault()

        # Create a new note via app workflow
        app.create_and_open_note("Architecture Notes")
        assert app.active_note_id == "architecture notes"
        created_file = demo_dir / "Architecture Notes.md"
        assert created_file.exists()

        # Edit note to add real link + new ghost link and save
        app.editor.text.insert(tk.END, "See [[Home]] and [[Brand New Ghost]].\n")
        app.editor.save_now()
        e2e_tk_root.update_idletasks()

        assert "[[Brand New Ghost]]" in read_markdown_file(str(created_file))

        # Home should gain a new incoming backlink from Architecture Notes
        app.open_note("home")
        e2e_tk_root.update_idletasks()
        assert any(
            bl.source_note_id == "architecture notes" for bl in app.backlinks_pane._backlinks
        )

        # Brand New Ghost appears as a Ghost Node in VaultGraph and Health tab
        assert "brand new ghost" in app.vault_graph.nodes
        assert app.vault_graph.nodes["brand new ghost"].is_ghost is True
        health_ghosts = [val for kind, val in app.sidebar._health_item_map.values() if kind == "ghost"]
        assert "Brand New Ghost" in health_ghosts


def test_e2e_ghost_node_click_to_create(
    e2e_tk_root: tk.Tk,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with launch_isolated_app(e2e_tk_root, tmp_path, monkeypatch) as (app, demo_dir):
        app.load_initial_vault()
        e2e_tk_root.update_idletasks()

        # Demo vault starts with "Future Research" as a ghost node
        assert app.vault_graph.nodes["future research"].is_ghost is True
        ghost_node = app.displayed_graph.nodes["future research"]
        gx, gy = app.graph_canvas.world_to_screen(ghost_node.x, ghost_node.y)

        # Simulate clicking the ghost node on GraphCanvas
        app.graph_canvas._on_press(SimpleNamespace(x=gx, y=gy))  # type: ignore[arg-type]
        app.graph_canvas._on_release(SimpleNamespace(x=gx, y=gy))  # type: ignore[arg-type]
        e2e_tk_root.update_idletasks()

        ghost_file = demo_dir / "Future Research.md"
        assert ghost_file.exists()
        assert app.active_note_id == "future research"
        assert app.editor.title_var.get() == "Future Research"
        assert app.vault_graph.nodes["future research"].is_ghost is False
        assert app.vault_graph.stats.ghost_count == 0


def test_e2e_one_click_link_unlinked_mention(
    e2e_tk_root: tk.Tk,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with launch_isolated_app(e2e_tk_root, tmp_path, monkeypatch) as (app, demo_dir):
        app.load_initial_vault()

        # "Systems Architecture" has an unlinked mention in Scratchpad.md
        app.open_note("systems architecture")
        e2e_tk_root.update_idletasks()

        backlinks_before = len(app.backlinks_pane._backlinks)
        mentions_before = len(app.backlinks_pane._mentions)
        assert mentions_before >= 1

        target_mention = next(
            m for m in app.backlinks_pane._mentions if m.source_note_id == "scratchpad"
        )
        app._on_link_unlinked_mention(target_mention)
        e2e_tk_root.update_idletasks()

        scratchpad_text = read_markdown_file(str(demo_dir / "Scratchpad.md"))
        assert "[[Systems Architecture]]" in scratchpad_text
        assert len(app.backlinks_pane._mentions) == mentions_before - 1
        assert len(app.backlinks_pane._backlinks) == backlinks_before + 1


def test_e2e_daily_note_and_local_graph_mode_switching(
    e2e_tk_root: tk.Tk,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with launch_isolated_app(e2e_tk_root, tmp_path, monkeypatch) as (app, demo_dir):
        app.load_initial_vault()

        # Trigger Daily Note creation & verify file on disk
        app.open_daily_note()
        e2e_tk_root.update_idletasks()
        today_iso = _dt.date.today().isoformat()
        daily_file = demo_dir / "Daily" / f"{today_iso}.md"
        assert daily_file.exists()
        assert app.active_note_id == today_iso
        assert app.editor.title_var.get() == today_iso

        # Switch graph modes: Global vs Local 1-Hop vs Local 2-Hop
        app.set_graph_mode("Global Graph")
        global_count = len(app.displayed_graph.nodes)
        assert global_count == len(app.vault_graph.nodes)

        # Daily Note only links to [[Home]], so 1-Hop has 2 nodes (Daily + Home),
        # while 2-Hop expands through Home to all of Home's neighbors
        app.set_graph_mode("Local 1-Hop")
        hop1_count = len(app.displayed_graph.nodes)
        assert hop1_count == 2
        assert hop1_count < global_count

        app.set_graph_mode("Local 2-Hop")
        hop2_count = len(app.displayed_graph.nodes)
        assert hop2_count > hop1_count
        assert hop2_count < global_count  # Orphan Scratchpad is still excluded
