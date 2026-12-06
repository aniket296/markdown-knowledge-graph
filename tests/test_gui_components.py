"""Automated Tkinter/TTK component, canvas physics, and interaction tests."""

from __future__ import annotations

from contextlib import contextmanager
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
from typing import Iterator

from src.core.force_layout import compute_force_layout
from src.core.graph_engine import get_backlinks, get_unlinked_mentions
from src.gui.components.backlinks_pane import BacklinksPane
from src.gui.components.graph_canvas import GraphCanvas
from src.gui.components.note_editor import NoteEditor
from src.gui.components.quick_switcher import QuickSwitcherDialog
from src.gui.components.toolbar import StudioToolbar
from src.gui.components.vault_sidebar import VaultSidebar
from src.gui.styles import apply_theme
from src.models.graph_model import VaultGraph
from src.models.note_model import NoteDocument, UnlinkedMention


import pytest


@pytest.fixture(scope="module")
def tk_root() -> Iterator[tk.Tk]:
    """Single withdrawn Tkinter root for the module to avoid Tcl re-init issues."""
    root = tk.Tk()
    root.withdraw()
    root.geometry("960x680")
    apply_theme(root)
    try:
        yield root
    finally:
        try:
            root.update_idletasks()
            root.destroy()
        except tk.TclError:
            pass


@contextmanager
def headless_tk_container(root: tk.Tk) -> Iterator[tk.Frame]:
    """Provide an isolated child container frame and clean up all child widgets/toplevels."""
    container = tk.Frame(root)
    container.pack(fill=tk.BOTH, expand=True)
    try:
        yield container
    finally:
        for child in list(root.winfo_children()):
            if child is not container and isinstance(child, tk.Toplevel):
                try:
                    child.destroy()
                except tk.TclError:
                    pass
        try:
            container.destroy()
            root.update_idletasks()
        except tk.TclError:
            pass


def _collect_widgets(widget: tk.Misc, cls: type) -> list[tk.Misc]:
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        if isinstance(child, cls):
            found.append(child)
        found.extend(_collect_widgets(child, cls))
    return found


# ---------------------------------------------------------------------------
# 2.1 Toolbar & Quick Switcher
# ---------------------------------------------------------------------------


def test_toolbar_buttons_and_graph_mode_callbacks(tk_root: tk.Tk) -> None:
    events: list[str] = []

    with headless_tk_container(tk_root) as host:
        tb = StudioToolbar(
            host,
            on_open_vault=lambda: events.append("open_vault"),
            on_load_demo=lambda: events.append("load_demo"),
            on_new_note=lambda: events.append("new_note"),
            on_daily_note=lambda: events.append("daily_note"),
            on_quick_switcher=lambda: events.append("quick_switcher"),
            on_graph_mode_change=lambda m: events.append(f"mode:{m}"),
            on_relayout=lambda: events.append("relayout"),
            on_reset_zoom=lambda: events.append("reset_zoom"),
        )
        tb.pack(fill=tk.X)
        tk_root.update_idletasks()

        buttons = _collect_widgets(tb, ttk.Button)
        assert len(buttons) == 7
        for btn in buttons:
            btn.invoke()

        for mode in ("Local 1-Hop", "Local 2-Hop", "Global Graph"):
            tb.set_graph_mode(mode)
            tb._handle_mode_selected(SimpleNamespace())  # type: ignore[arg-type]

    assert set(events) >= {
        "open_vault",
        "load_demo",
        "new_note",
        "daily_note",
        "quick_switcher",
        "relayout",
        "reset_zoom",
        "mode:Local 1-Hop",
        "mode:Local 2-Hop",
        "mode:Global Graph",
    }


def test_quick_switcher_filtering_navigation_create_and_escape(
    tk_root: tk.Tk,
    sample_notes: dict[str, NoteDocument],
) -> None:
    selected: list[str] = []
    created: list[str] = []

    with headless_tk_container(tk_root) as host:
        # 1. Partial query + Down/Up + Enter opens note
        dlg = QuickSwitcherDialog(
            host,
            notes=sample_notes,
            on_select_note=selected.append,
            on_create_note=created.append,
        )
        tk_root.update_idletasks()
        dlg.query_var.set("Note")
        tk_root.update_idletasks()
        assert dlg.listbox.size() >= 3

        dlg._move_selection_down(SimpleNamespace())  # type: ignore[arg-type]
        assert dlg.listbox.curselection() == (1,)
        dlg._move_selection_up(SimpleNamespace())  # type: ignore[arg-type]
        assert dlg.listbox.curselection() == (0,)
        dlg._confirm_selection(SimpleNamespace())  # type: ignore[arg-type]
        assert len(selected) == 1
        assert not dlg.winfo_exists()

        # 2. Non-existent query + Enter triggers create callback
        dlg2 = QuickSwitcherDialog(
            host,
            notes=sample_notes,
            on_select_note=selected.append,
            on_create_note=created.append,
        )
        dlg2.query_var.set("Brand New Concept")
        tk_root.update_idletasks()
        # Select last item ("+ Create new note ...")
        last_idx = dlg2.listbox.size() - 1
        dlg2.listbox.selection_clear(0, tk.END)
        dlg2.listbox.selection_set(last_idx)
        dlg2._confirm_selection(SimpleNamespace())  # type: ignore[arg-type]
        assert created == ["Brand New Concept"]

        # 3. Escape binding is registered and cleanly destroys modal
        dlg3 = QuickSwitcherDialog(
            host,
            notes=sample_notes,
            on_select_note=selected.append,
            on_create_note=created.append,
        )
        tk_root.update_idletasks()
        assert dlg3.bind("<Escape>")
        assert dlg3.entry.bind("<Escape>")
        dlg3._dismiss()
        tk_root.update_idletasks()
        assert not dlg3.winfo_exists()


# ---------------------------------------------------------------------------
# 2.2 Vault Sidebar
# ---------------------------------------------------------------------------


def test_vault_sidebar_notes_tags_and_health_tabs(
    tk_root: tk.Tk,
    sample_notes: dict[str, NoteDocument],
    sample_graph: VaultGraph,
) -> None:
    opened_notes: list[str] = []
    created_ghosts: list[str] = []
    highlights: list[set[str]] = []

    with headless_tk_container(tk_root) as host:
        sb = VaultSidebar(
            host,
            on_select_note=opened_notes.append,
            on_create_ghost=created_ghosts.append,
            on_highlight_nodes=highlights.append,
        )
        sb.pack(fill=tk.BOTH, expand=True)
        sb.update_vault(sample_notes, sample_graph)
        tk_root.update_idletasks()

        # Notes Tab: tree has folders & all 5 notes
        assert len(sb._note_to_tree_item) == 5

        # Live search filter narrows tree and highlights matching nodes
        sb.search_var.set("completely isolated")
        tk_root.update_idletasks()
        assert set(sb._note_to_tree_item.keys()) == {"orphan note"}
        assert highlights[-1] == {"orphan note"}

        sb.clear_filters()
        tk_root.update_idletasks()
        assert len(sb._note_to_tree_item) == 5

        # #Tags Tab: verify tag counts and click triggers filter + highlight
        tag_items = sb.tags_tree.get_children()
        assert "tag::concept" in tag_items
        assert int(sb.tags_tree.item("tag::concept", "values")[0]) == 2
        sb.tags_tree.selection_set("tag::concept")
        sb._on_tag_selected(SimpleNamespace())  # type: ignore[arg-type]
        assert highlights[-1] == {"alpha note", "beta note"}

        # Health Tab: verify exact orphan & ghost entries and click callbacks
        orphan_entries = [iid for iid, (k, _) in sb._health_item_map.items() if k == "orphan"]
        ghost_entries = [iid for iid, (k, _) in sb._health_item_map.items() if k == "ghost"]
        assert len(orphan_entries) == 1
        assert len(ghost_entries) == 1

        sb.health_tree.selection_set(orphan_entries[0])
        sb._on_health_item_select(SimpleNamespace())  # type: ignore[arg-type]
        assert opened_notes == ["orphan note"]

        sb.health_tree.selection_set(ghost_entries[0])
        sb._on_health_item_select(SimpleNamespace())  # type: ignore[arg-type]
        assert created_ghosts == ["Ghost Target"]


# ---------------------------------------------------------------------------
# 2.3 Markdown Note Editor
# ---------------------------------------------------------------------------


def test_note_editor_syntax_autocomplete_ctrl_click_and_save(
    tk_root: tk.Tk,
    sample_notes: dict[str, NoteDocument],
) -> None:
    saved: list[tuple[str, str]] = []
    navigated: list[str] = []

    with headless_tk_container(tk_root) as host:
        ed = NoteEditor(
            host,
            on_save_content=lambda nid, content: saved.append((nid, content)),
            on_navigate_wikilink=navigated.append,
            debounce_ms=200,
        )
        ed.pack(fill=tk.BOTH, expand=True)
        ed.set_vault_titles([d.title for d in sample_notes.values()])
        ed.load_note(sample_notes["index"])
        tk_root.update_idletasks()

        # Verify title, word count, and syntax tags
        assert ed.title_var.get() == "Index"
        assert "word" in ed.word_count_var.get()
        assert len(ed.text.tag_ranges("frontmatter")) >= 2
        assert len(ed.text.tag_ranges("h1")) >= 2
        assert len(ed.text.tag_ranges("wikilink")) >= 6
        assert len(ed.text.tag_ranges("tag")) >= 4
        assert len(ed.text.tag_ranges("code")) >= 2

        # Ctrl+Click navigation strips |Alias and #Heading
        # Line 9 of Index.md: "Start with [[Alpha Note|Alpha Display]] and [[Beta Note#Deep Dive]]."
        ed.text.mark_set(tk.INSERT, "9.15")
        line_text = ed.text.get("9.0", "9.end")
        alpha_col = line_text.index("Alpha Note")
        beta_col = line_text.index("Beta Note")

        # Patch text.index('@x,y') behavior by testing exact character coordinates via real line lookup
        orig_index = ed.text.index
        try:
            ed.text.index = lambda spec: f"9.{alpha_col}" if str(spec).startswith("@") else orig_index(spec)  # type: ignore[method-assign]
            ed._on_ctrl_click(SimpleNamespace(x=10, y=10))  # type: ignore[arg-type]
            ed.text.index = lambda spec: f"9.{beta_col}" if str(spec).startswith("@") else orig_index(spec)  # type: ignore[method-assign]
            ed._on_ctrl_click(SimpleNamespace(x=10, y=10))  # type: ignore[arg-type]
        finally:
            ed.text.index = orig_index  # type: ignore[method-assign]

        assert navigated == ["Alpha Note", "Beta Note"]

        # WikiLink autocomplete popup & insertion
        ed.text.insert(tk.END, "\nTesting [[Alp")
        ed.text.mark_set(tk.INSERT, "end-1c")
        ed._check_wikilink_autocomplete()
        tk_root.update_idletasks()
        assert ed._popup is not None and ed._popup.winfo_exists()
        assert "Alpha Note" in ed._popup_candidates
        ed._accept_autocomplete()
        assert "Testing [[Alpha Note]]" in ed.get_content()

        # Save & dirty state
        ed._handle_save_shortcut(SimpleNamespace())  # type: ignore[arg-type]
        assert len(saved) == 1
        assert saved[0][0] == "index"
        assert "Testing [[Alpha Note]]" in saved[0][1]


# ---------------------------------------------------------------------------
# 2.4 Interactive Graph Canvas & Backlinks Pane
# ---------------------------------------------------------------------------


def test_graph_canvas_rendering_pan_zoom_drag_and_hit_test(
    tk_root: tk.Tk,
    sample_graph: VaultGraph,
) -> None:
    compute_force_layout(sample_graph, width=700.0, height=500.0, iterations=80, seed=42)
    selected_nodes: list[str] = []
    clicked_ghosts: list[str] = []

    with headless_tk_container(tk_root) as host:
        gc = GraphCanvas(
            host,
            on_select_note=selected_nodes.append,
            on_create_ghost=clicked_ghosts.append,
        )
        gc.pack(fill=tk.BOTH, expand=True)
        tk_root.update_idletasks()

        gc.set_graph(
            sample_graph,
            active_note_id="index",
            highlighted_ids={"alpha note"},
            fit_view=True,
        )
        tk_root.update_idletasks()

        # Canvas should contain ovals, lines, and labels
        all_items = gc.canvas.find_all()
        assert len(all_items) >= len(sample_graph.nodes) + len(sample_graph.edges)

        # Zoom in & zoom out around canvas center
        zoom_before = gc._zoom
        gc._on_mouse_wheel(SimpleNamespace(x=200, y=200, delta=120, num=None))  # type: ignore[arg-type]
        assert gc._zoom > zoom_before
        gc._on_mouse_wheel(SimpleNamespace(x=200, y=200, delta=-120, num=None))  # type: ignore[arg-type]
        assert abs(gc._zoom - zoom_before) < 1e-4

        # Background pan on guaranteed empty coordinate
        off_x0, off_y0 = gc._offset_x, gc._offset_y
        assert gc.hit_test_node(2, 2) is None
        gc._on_press(SimpleNamespace(x=2, y=2))  # type: ignore[arg-type]
        gc._on_drag(SimpleNamespace(x=52, y=42))  # type: ignore[arg-type]
        gc._on_release(SimpleNamespace(x=52, y=42))  # type: ignore[arg-type]
        assert abs(gc._offset_x - (off_x0 + 50.0)) < 1e-4
        assert abs(gc._offset_y - (off_y0 + 40.0)) < 1e-4

        # Reset zoom restores fit transform
        gc.reset_view(redraw=True)
        assert gc._offset_x != off_x0 + 50.0 or gc._offset_y != off_y0 + 40.0

        # Click real node -> on_select_note fires
        alpha = sample_graph.nodes["alpha note"]
        ax, ay = gc.world_to_screen(alpha.x, alpha.y)
        assert gc.hit_test_node(ax, ay) == "alpha note"
        gc._on_press(SimpleNamespace(x=ax, y=ay))  # type: ignore[arg-type]
        gc._on_release(SimpleNamespace(x=ax, y=ay))  # type: ignore[arg-type]
        assert selected_nodes == ["alpha note"]

        # Drag real node -> updates world coordinates without firing click
        orig_x, orig_y = alpha.x, alpha.y
        gc._on_press(SimpleNamespace(x=ax, y=ay))  # type: ignore[arg-type]
        gc._on_drag(SimpleNamespace(x=ax + 40, y=ay + 30))  # type: ignore[arg-type]
        gc._on_release(SimpleNamespace(x=ax + 40, y=ay + 30))  # type: ignore[arg-type]
        assert alpha.x != orig_x or alpha.y != orig_y
        assert selected_nodes == ["alpha note"]  # No extra click fired on drag

        # Click ghost node -> on_create_ghost fires
        ghost = sample_graph.nodes["ghost target"]
        gx, gy = gc.world_to_screen(ghost.x, ghost.y)
        assert gc.hit_test_node(gx, gy) == "ghost target"
        gc._on_press(SimpleNamespace(x=gx, y=gy))  # type: ignore[arg-type]
        gc._on_release(SimpleNamespace(x=gx, y=gy))  # type: ignore[arg-type]
        assert clicked_ghosts == ["Ghost Target"]


def test_backlinks_pane_rendering_and_link_mention_callback(
    tk_root: tk.Tk,
    sample_notes: dict[str, NoteDocument],
) -> None:
    opened: list[tuple[str, int]] = []
    linked: list[UnlinkedMention] = []

    backlinks = get_backlinks("beta note", sample_notes)
    mentions = get_unlinked_mentions(sample_notes["beta note"], sample_notes)
    assert len(backlinks) >= 1
    assert len(mentions) == 1

    with headless_tk_container(tk_root) as host:
        pane = BacklinksPane(
            host,
            on_open_backlink=lambda sid, ln: opened.append((sid, ln)),
            on_link_mention=linked.append,
        )
        pane.pack(fill=tk.BOTH, expand=True)
        pane.update_relations(backlinks, mentions)
        tk_root.update_idletasks()

        assert f"Incoming Backlinks ({len(backlinks)})" == pane.notebook.tab(0, "text")
        assert f"Unlinked Mentions ({len(mentions)})" == pane.notebook.tab(1, "text")

        # Invoke the "🔗 Link" button inside the Unlinked Mentions tab
        link_buttons = _collect_widgets(pane.um_inner, ttk.Button)
        assert len(link_buttons) == 1
        link_buttons[0].invoke()

        assert len(linked) == 1
        assert linked[0] == mentions[0]
