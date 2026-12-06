"""Main Tkinter/TTK PKM Studio application shell."""

from __future__ import annotations

import queue
import tkinter as tk
from tkinter import filedialog, simpledialog, ttk

from src.core.graph_engine import build_vault_graph
from src.core.vault_indexer import index_vault
from src.gui.components.quick_switcher import QuickSwitcherDialog
from src.gui.components.toolbar import StudioToolbar
from src.gui.styles import COLORS, apply_theme
from src.models.graph_model import VaultGraph, VaultStats
from src.models.note_model import NoteDocument
from src.utils.config import (
    get_asset_path,
    get_daily_notes_subdir,
    get_default_demo_vault_dir,
    get_last_vault_path,
    set_last_vault_path,
)
from src.utils.file_ops import (
    create_demo_vault,
    create_note_file,
    create_or_open_daily_note,
)
from src.utils.logger import get_logger, get_status_queue

logger = get_logger("gui.app")


class KnowledgeGraphApp:
    """Top-level desktop application controller for Local Markdown Knowledge Base & Graph Visualizer."""

    APP_TITLE = "Local Markdown Knowledge Base & Graph Visualizer"

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(self.APP_TITLE)
        self.root.geometry("1400x860")
        self.root.minsize(980, 620)

        self.style = apply_theme(self.root)
        self._apply_window_icon()

        self.vault_path: str = ""
        self.notes: dict[str, NoteDocument] = {}
        self.vault_graph: VaultGraph = VaultGraph(nodes={}, edges=[], stats=VaultStats(0, 0, 0, 0))
        self.active_note_id: str | None = None
        self.graph_mode: str = "Global Graph"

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

        self.workspace_frame = ttk.Frame(self.root, style="Canvas.TFrame")
        self.workspace_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Bottom Vault Health Stats Bar
        self.status_bar = ttk.Frame(self.root, style="StatusBar.TFrame", padding=(12, 5))
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        self.stats_var = tk.StringVar(value="Notes: 0 | Links: 0 | Ghosts: 0 | Orphans: 0 | Hub: —")
        self.status_msg_var = tk.StringVar(value="Ready")

        ttk.Label(self.status_bar, textvariable=self.stats_var, style="Accent.TLabel").pack(side=tk.LEFT)
        ttk.Label(self.status_bar, textvariable=self.status_msg_var, style="Status.TLabel").pack(side=tk.RIGHT)

    def _bind_shortcuts(self) -> None:
        self.root.bind_all("<Control-k>", lambda _e: self.open_quick_switcher())
        self.root.bind_all("<Control-K>", lambda _e: self.open_quick_switcher())
        self.root.bind_all("<Control-n>", lambda _e: self.create_new_note_dialog())
        self.root.bind_all("<Control-N>", lambda _e: self.create_new_note_dialog())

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
        set_last_vault_path(vault_dir)
        self.reindex_vault()
        logger.info("Opened vault: %s (%d notes)", vault_dir, len(self.notes))

    def reindex_vault(self) -> None:
        if not self.vault_path:
            return
        self.notes = index_vault(self.vault_path)
        self.vault_graph = build_vault_graph(self.notes)
        self._update_stats_bar()

    def _update_stats_bar(self) -> None:
        s = self.vault_graph.stats
        hub_text = f"{s.hub_note_title} ({s.hub_degree})" if s.hub_note_title else "—"
        self.stats_var.set(
            f"Notes: {s.total_notes}  |  Links: {s.total_links}  |  "
            f"Ghosts: {s.ghost_count}  |  Orphans: {s.orphan_count}  |  Hub: {hub_text}"
        )

    def open_note(self, note_id: str) -> None:
        if note_id in self.notes:
            self.active_note_id = note_id
            logger.info("Opened note: %s", self.notes[note_id].title)

    def create_new_note_dialog(self) -> None:
        if not self.vault_path:
            self.load_demo_vault()
        title = simpledialog.askstring("New Note", "Enter note title:", parent=self.root)
        if title and title.strip():
            self.create_and_open_note(title.strip())

    def create_and_open_note(self, title: str) -> None:
        if not self.vault_path:
            self.load_demo_vault()
        create_note_file(self.vault_path, title)
        self.reindex_vault()
        target_id = title.strip().lower()
        if target_id in self.notes:
            self.open_note(target_id)

    def open_daily_note(self) -> None:
        if not self.vault_path:
            self.load_demo_vault()
        daily_path = create_or_open_daily_note(self.vault_path, get_daily_notes_subdir())
        self.reindex_vault()
        for note_id, doc in self.notes.items():
            if doc.file_path == daily_path:
                self.open_note(note_id)
                break

    def open_quick_switcher(self) -> None:
        QuickSwitcherDialog(
            self.root,
            notes=self.notes,
            on_select_note=self.open_note,
            on_create_note=self.create_and_open_note,
        )

    def set_graph_mode(self, mode: str) -> None:
        self.graph_mode = mode
        self.toolbar.set_graph_mode(mode)
        logger.info("Graph mode: %s", mode)

    def relayout_graph(self) -> None:
        logger.info("Re-computing force-directed graph layout")

    def reset_graph_zoom(self) -> None:
        logger.info("Reset graph zoom and pan")

    def load_initial_vault(self) -> None:
        last_vault = get_last_vault_path()
        if last_vault:
            self.load_vault(last_vault)
        else:
            self.load_demo_vault()
