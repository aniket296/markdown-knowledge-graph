"""Complete 3-pane PKM Studio wiring: VaultSidebar, NoteEditor, GraphCanvas, and BacklinksPane."""

from __future__ import annotations

import queue
import tkinter as tk
from tkinter import filedialog, simpledialog, ttk

from src.core.force_layout import compute_force_layout
from src.core.graph_engine import (
    build_lookup_table,
    build_vault_graph,
    extract_local_subgraph,
    get_backlinks,
    get_unlinked_mentions,
    link_unlinked_mention,
)
from src.core.vault_indexer import index_vault
from src.gui.components.backlinks_pane import BacklinksPane
from src.gui.components.graph_canvas import GraphCanvas
from src.gui.components.note_editor import NoteEditor
from src.gui.components.quick_switcher import QuickSwitcherDialog
from src.gui.components.toolbar import StudioToolbar
from src.gui.components.vault_sidebar import VaultSidebar
from src.gui.styles import apply_theme
from src.models.graph_model import VaultGraph, VaultStats
from src.models.note_model import NoteDocument, UnlinkedMention
from src.utils.config import (
    get_asset_path,
    get_daily_notes_subdir,
    get_default_demo_vault_dir,
    get_graph_physics_iterations,
    get_index_debounce_ms,
    get_last_vault_path,
    set_last_vault_path,
)
from src.utils.file_ops import (
    create_demo_vault,
    create_note_file,
    create_or_open_daily_note,
    write_markdown_file,
)
from src.utils.logger import get_logger, get_status_queue

logger = get_logger("gui.app")


class KnowledgeGraphApp:
    """Top-level desktop application controller for Local Markdown Knowledge Base & Graph Visualizer."""

    APP_TITLE = "Local Markdown Knowledge Base & Graph Visualizer"

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(self.APP_TITLE)
        self.root.geometry("1440x880")
        self.root.minsize(1020, 640)

        self.style = apply_theme(self.root)
        self._apply_window_icon()

        self.vault_path: str = ""
        self.notes: dict[str, NoteDocument] = {}
        self.vault_graph: VaultGraph = VaultGraph(nodes={}, edges=[], stats=VaultStats(0, 0, 0, 0))
        self.displayed_graph: VaultGraph = self.vault_graph
        self.active_note_id: str | None = None
        self.highlighted_node_ids: set[str] = set()
        self.graph_mode: str = "Global Graph"
        self._layout_seed: int = 42

        self._build_layout()
        self._bind_shortcuts()
        self._poll_status_queue()

    def _apply_window_icon(self) -> None:
        icon_path = get_asset_path("assets/app_icon.ico")
        if icon_path.exists():
            try:
                self.root.iconbitmap(default=str(icon_path))
            except tk.TclError:
                pass

    def _build_layout(self) -> None:
        self.toolbar = StudioToolbar(
            self.root,
            on_open_vault=self.open_vault_dialog,
            on_load_demo=self.load_demo_vault,
            on_new_note=self.create_new_note_dialog,
            on_daily_note=self.open_daily_note,
            on_quick_switcher=self.open_quick_switcher,
            on_graph_mode_change=self.set_graph_mode,
            on_relayout=self.relayout_graph,
            on_reset_zoom=self.reset_graph_zoom,
        )
        self.toolbar.pack(side=tk.TOP, fill=tk.X)

        # Main 3-pane horizontal PanedWindow
        self.main_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.main_paned.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Left Pane: VaultSidebar (Notes / #Tags / Health)
        self.sidebar = VaultSidebar(
            self.main_paned,
            on_select_note=self.open_note,
            on_create_ghost=self.create_and_open_note,
            on_highlight_nodes=self._on_highlight_nodes,
        )
        self.main_paned.add(self.sidebar, weight=1)

        # Center Pane: NoteEditor
        self.editor = NoteEditor(
            self.main_paned,
            on_save_content=self._on_editor_save,
            on_navigate_wikilink=self._on_navigate_wikilink,
            debounce_ms=get_index_debounce_ms(),
        )
        self.main_paned.add(self.editor, weight=3)

        # Right Pane: Vertical split (GraphCanvas top + BacklinksPane bottom)
        self.right_paned = ttk.PanedWindow(self.main_paned, orient=tk.VERTICAL)
        self.main_paned.add(self.right_paned, weight=2)

        self.graph_canvas = GraphCanvas(
            self.right_paned,
            on_select_note=self.open_note,
            on_create_ghost=self.create_and_open_note,
        )
        self.right_paned.add(self.graph_canvas, weight=3)

        self.backlinks_pane = BacklinksPane(
            self.right_paned,
            on_open_backlink=self._on_open_backlink,
            on_link_mention=self._on_link_unlinked_mention,
        )
        self.right_paned.add(self.backlinks_pane, weight=2)

        # Bottom Vault Health Stats Bar
        self.status_bar = ttk.Frame(self.root, style="StatusBar.TFrame", padding=(12, 5))
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        self.stats_var = tk.StringVar(value="Notes: 0 | Links: 0 | Ghosts: 0 | Orphans: 0 | Hub: —")
        self.status_msg_var = tk.StringVar(value="Ready")

        ttk.Label(self.status_bar, textvariable=self.stats_var, style="Accent.TLabel").pack(side=tk.LEFT)
        ttk.Label(self.status_bar, textvariable=self.status_msg_var, style="Status.TLabel").pack(side=tk.RIGHT)

        # Set ergonomic initial pane proportions once geometry is realized
        self.root.after(120, self._apply_initial_sashes)

    def _apply_initial_sashes(self) -> None:
        try:
            total_w = self.main_paned.winfo_width()
            total_h = self.right_paned.winfo_height()
            if total_w > 600:
                self.main_paned.sashpos(0, int(total_w * 0.20))
                self.main_paned.sashpos(1, int(total_w * 0.58))
            if total_h > 400:
                self.right_paned.sashpos(0, int(total_h * 0.58))
        except tk.TclError:
            pass

    def _bind_shortcuts(self) -> None:
        self.root.bind_all("<Control-k>", lambda _e: self.open_quick_switcher())
        self.root.bind_all("<Control-K>", lambda _e: self.open_quick_switcher())
        self.root.bind_all("<Control-n>", lambda _e: self.create_new_note_dialog())
        self.root.bind_all("<Control-N>", lambda _e: self.create_new_note_dialog())
        self.root.bind_all("<Control-s>", lambda _e: self.editor.save_now())
        self.root.bind_all("<Control-S>", lambda _e: self.editor.save_now())

    def _poll_status_queue(self) -> None:
        q = get_status_queue()
        try:
            while True:
                msg = q.get_nowait()
                self.status_msg_var.set(msg)
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(250, self._poll_status_queue)

    # ------------------------------------------------------------------
    # Vault & Indexing Lifecycle
    # ------------------------------------------------------------------
    def load_initial_vault(self) -> None:
        """Open the last used vault, or seed and open the built-in Demo Knowledge Vault."""
        try:
            last_vault = get_last_vault_path()
        except OSError:
            last_vault = None
        if last_vault:
            self.load_vault(last_vault)
        else:
            self.load_demo_vault()

    def open_vault_dialog(self) -> None:
        selected = filedialog.askdirectory(title="Select Local Markdown Vault Folder")
        if selected:
            self.load_vault(selected)

    def load_demo_vault(self) -> None:
        demo_dir = str(get_default_demo_vault_dir())
        create_demo_vault(demo_dir)
        self.load_vault(demo_dir)

    def load_vault(self, vault_dir: str) -> None:
        self.vault_path = vault_dir
        try:
            set_last_vault_path(vault_dir)
        except OSError:
            pass
        self.active_note_id = None
        self.highlighted_node_ids.clear()
        self.root.title(f"{self.APP_TITLE} — {vault_dir}")

        self.reindex_vault(relayout=True)

        if "home" in self.notes:
            self.open_note("home")
        elif self.notes:
            first_id = sorted(self.notes.keys())[0]
            self.open_note(first_id)
        else:
            self.editor.clear_editor()
            self.backlinks_pane.update_relations([], [])

        logger.info("Opened vault: %s (%d notes)", vault_dir, len(self.notes))

    def reindex_vault(self, relayout: bool = False) -> None:
        """Re-scan the local vault, rebuild the graph, and synchronize all panes."""
        if not self.vault_path:
            return

        # Preserve existing coordinates when doing incremental edits so the graph doesn't jump
        prev_coords = {nid: (n.x, n.y) for nid, n in self.vault_graph.nodes.items()}

        self.notes = index_vault(self.vault_path)
        self.vault_graph = build_vault_graph(self.notes)

        needs_layout = relayout or not prev_coords or any(
            nid not in prev_coords for nid in self.vault_graph.nodes
        )
        if needs_layout:
            compute_force_layout(
                self.vault_graph,
                width=720.0,
                height=520.0,
                iterations=get_graph_physics_iterations(),
                seed=self._layout_seed,
            )
        else:
            for nid, node in self.vault_graph.nodes.items():
                node.x, node.y = prev_coords[nid]

        self.sidebar.update_vault(self.notes, self.vault_graph)
        self.editor.set_vault_titles([doc.title for doc in self.notes.values()])
        self._update_stats_bar()
        self._refresh_graph_view(fit_view=relayout)
        self._refresh_backlinks()

    def _update_stats_bar(self) -> None:
        s = self.vault_graph.stats
        hub_text = f"{s.hub_note_title} ({s.hub_degree})" if s.hub_note_title else "—"
        self.stats_var.set(
            f"Notes: {s.total_notes}  |  Links: {s.total_links}  |  "
            f"Ghosts: {s.ghost_count}  |  Orphans: {s.orphan_count}  |  Hub: {hub_text}"
        )

    # ------------------------------------------------------------------
    # Note Selection, Creation, Editing & Daily Notes
    # ------------------------------------------------------------------
    def open_note(self, note_id: str) -> None:
        if note_id not in self.notes:
            return
        self.active_note_id = note_id
        doc = self.notes[note_id]
        self.editor.load_note(doc)
        self.sidebar.select_active_note(note_id)
        self._refresh_backlinks()

        if self.graph_mode != "Global Graph":
            self._refresh_graph_view(fit_view=True)
        else:
            self.graph_canvas.set_active_note(note_id)

        logger.info("Opened note: %s", doc.title)

    def create_new_note_dialog(self) -> None:
        if not self.vault_path:
            self.load_demo_vault()
        title = simpledialog.askstring("New Note", "Enter note title:", parent=self.root)
        if title and title.strip():
            self.create_and_open_note(title.strip())

    def create_and_open_note(self, title: str) -> None:
        if not self.vault_path:
            self.load_demo_vault()

        lookup = build_lookup_table(self.notes)
        existing_id = lookup.get(title.strip().lower())
        if existing_id and existing_id in self.notes:
            self.open_note(existing_id)
            return

        created_path = create_note_file(self.vault_path, title)
        self.reindex_vault(relayout=True)

        for nid, doc in self.notes.items():
            if doc.file_path == created_path or nid == title.strip().lower():
                self.open_note(nid)
                logger.info("Created note: %s", doc.title)
                break

    def open_daily_note(self) -> None:
        if not self.vault_path:
            self.load_demo_vault()
        daily_path = create_or_open_daily_note(self.vault_path, get_daily_notes_subdir())
        self.reindex_vault(relayout=True)
        for nid, doc in self.notes.items():
            if doc.file_path == daily_path:
                self.open_note(nid)
                logger.info("Opened Daily Note: %s", doc.title)
                break

    def open_quick_switcher(self) -> None:
        QuickSwitcherDialog(
            self.root,
            notes=self.notes,
            on_select_note=self.open_note,
            on_create_note=self.create_and_open_note,
        )

    def _on_editor_save(self, note_id: str, content: str) -> None:
        doc = self.notes.get(note_id)
        if doc is None:
            return
        if content == doc.raw_content:
            return
        write_markdown_file(doc.file_path, content)
        self.reindex_vault(relayout=False)
        logger.info("Saved & re-indexed: %s", doc.title)

    def _on_navigate_wikilink(self, target_title: str) -> None:
        lookup = build_lookup_table(self.notes)
        resolved = lookup.get(target_title.strip().lower())
        if resolved and resolved in self.notes:
            self.open_note(resolved)
        else:
            self.create_and_open_note(target_title.strip())

    # ------------------------------------------------------------------
    # Graph Modes, Physics Re-Layout & Backlinks Sync
    # ------------------------------------------------------------------
    def _refresh_graph_view(self, fit_view: bool = False) -> None:
        if self.graph_mode == "Local 1-Hop" and self.active_note_id in self.vault_graph.nodes:
            sub = extract_local_subgraph(self.vault_graph, self.active_note_id, depth=1)
            compute_force_layout(
                sub,
                width=680.0,
                height=480.0,
                iterations=min(80, get_graph_physics_iterations()),
                seed=self._layout_seed,
            )
            self.displayed_graph = sub
        elif self.graph_mode == "Local 2-Hop" and self.active_note_id in self.vault_graph.nodes:
            sub = extract_local_subgraph(self.vault_graph, self.active_note_id, depth=2)
            compute_force_layout(
                sub,
                width=680.0,
                height=480.0,
                iterations=min(100, get_graph_physics_iterations()),
                seed=self._layout_seed,
            )
            self.displayed_graph = sub
        else:
            self.displayed_graph = self.vault_graph

        self.graph_canvas.set_graph(
            self.displayed_graph,
            active_note_id=self.active_note_id,
            highlighted_ids=self.highlighted_node_ids,
            fit_view=fit_view,
        )

    def set_graph_mode(self, mode: str) -> None:
        self.graph_mode = mode
        self.toolbar.set_graph_mode(mode)
        self._refresh_graph_view(fit_view=True)
        logger.info("Graph mode: %s", mode)

    def relayout_graph(self) -> None:
        self._layout_seed += 1
        compute_force_layout(
            self.vault_graph,
            width=720.0,
            height=520.0,
            iterations=get_graph_physics_iterations(),
            seed=self._layout_seed,
        )
        self._refresh_graph_view(fit_view=True)
        logger.info("Re-computed force layout (seed=%d)", self._layout_seed)

    def reset_graph_zoom(self) -> None:
        self.graph_canvas.reset_view(redraw=True)
        logger.info("Reset graph viewport zoom and pan")

    def _on_highlight_nodes(self, node_ids: set[str]) -> None:
        self.highlighted_node_ids = set(node_ids)
        self.graph_canvas.set_highlighted_nodes(self.highlighted_node_ids)

    def _refresh_backlinks(self) -> None:
        if not self.active_note_id or self.active_note_id not in self.notes:
            self.backlinks_pane.update_relations([], [])
            return
        active_doc = self.notes[self.active_note_id]
        backlinks = get_backlinks(self.active_note_id, self.notes)
        mentions = get_unlinked_mentions(active_doc, self.notes)
        self.backlinks_pane.update_relations(backlinks, mentions)

    def _on_open_backlink(self, source_note_id: str, line_number: int) -> None:
        if source_note_id in self.notes:
            self.open_note(source_note_id)
            self.editor.jump_to_line(line_number)

    def _on_link_unlinked_mention(self, mention: UnlinkedMention) -> None:
        if not self.active_note_id or self.active_note_id not in self.notes:
            return
        source_doc = self.notes.get(mention.source_note_id)
        target_doc = self.notes[self.active_note_id]
        if source_doc is None:
            return

        updated_md = link_unlinked_mention(source_doc, mention, target_title=target_doc.title)
        if updated_md != source_doc.raw_content:
            write_markdown_file(source_doc.file_path, updated_md)
            self.reindex_vault(relayout=False)
            logger.info("Linked mention in %s -> [[%s]]", source_doc.title, target_doc.title)
