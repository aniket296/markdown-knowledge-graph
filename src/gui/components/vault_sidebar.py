"""Left-hand Vault Explorer sidebar with Notes, #Tags, and Vault Health tabs."""

from __future__ import annotations

from collections import Counter
import tkinter as tk
from tkinter import ttk
from typing import Callable

from src.core.search_engine import search_vault
from src.gui.styles import COLORS, FONTS
from src.models.graph_model import VaultGraph
from src.models.note_model import NoteDocument


class VaultSidebar(ttk.Frame):
    """Three-tab sidebar: Notes tree + search, #Tags browser, and Vault Health (Orphans & Ghosts)."""

    def __init__(
        self,
        parent: tk.Misc,
        on_select_note: Callable[[str], None],
        on_create_ghost: Callable[[str], None],
        on_highlight_nodes: Callable[[set[str]], None],
    ) -> None:
        super().__init__(parent, style="TFrame")
        self._on_select_note = on_select_note
        self._on_create_ghost = on_create_ghost
        self._on_highlight_nodes = on_highlight_nodes

        self._notes: dict[str, NoteDocument] = {}
        self._graph: VaultGraph | None = None
        self._active_note_id: str | None = None
        self._active_tag_filter: str | None = None
        self._tree_item_to_note: dict[str, str] = {}
        self._note_to_tree_item: dict[str, str] = {}
        self._health_item_map: dict[str, tuple[str, str]] = {}

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self._build_notes_tab()
        self._build_tags_tab()
        self._build_health_tab()

    def _build_notes_tab(self) -> None:
        tab = ttk.Frame(self.notebook, style="TFrame", padding=8)
        self.notebook.add(tab, text="Notes")

        search_row = ttk.Frame(tab, style="TFrame")
        search_row.pack(fill=tk.X, pady=(0, 6))

        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(search_row, textvariable=self.search_var)
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        self.search_var.trace_add("write", lambda *_: self._apply_note_filter())

        ttk.Button(
            search_row,
            text="✕",
            width=3,
            style="Toolbar.TButton",
            command=self.clear_filters,
        ).pack(side=tk.RIGHT)

        self.filter_banner_var = tk.StringVar(value="")
        self.filter_banner = ttk.Label(tab, textvariable=self.filter_banner_var, style="Muted.TLabel")
        self.filter_banner.pack(anchor=tk.W, pady=(0, 4))

        tree_frame = ttk.Frame(tab, style="TFrame")
        tree_frame.pack(fill=tk.BOTH, expand=True)

        self.notes_tree = ttk.Treeview(tree_frame, show="tree", selectmode="browse")
        tree_scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.notes_tree.yview)
        self.notes_tree.configure(yscrollcommand=tree_scroll.set)

        self.notes_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.notes_tree.bind("<<TreeviewSelect>>", self._on_note_tree_select)

    def _build_tags_tab(self) -> None:
        tab = ttk.Frame(self.notebook, style="TFrame", padding=8)
        self.notebook.add(tab, text="#Tags")

        header_row = ttk.Frame(tab, style="TFrame")
        header_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(header_row, text="Click a tag to filter & highlight", style="Muted.TLabel").pack(side=tk.LEFT)
        ttk.Button(
            header_row,
            text="Clear",
            style="Toolbar.TButton",
            command=self.clear_filters,
        ).pack(side=tk.RIGHT)

        list_frame = ttk.Frame(tab, style="TFrame")
        list_frame.pack(fill=tk.BOTH, expand=True)

        self.tags_tree = ttk.Treeview(
            list_frame,
            columns=("count",),
            show="tree headings",
            selectmode="browse",
        )
        self.tags_tree.heading("#0", text="Tag", anchor=tk.W)
        self.tags_tree.heading("count", text="Notes", anchor=tk.E)
        self.tags_tree.column("#0", width=160, stretch=True)
        self.tags_tree.column("count", width=55, stretch=False, anchor=tk.E)

        tag_scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tags_tree.yview)
        self.tags_tree.configure(yscrollcommand=tag_scroll.set)

        self.tags_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tag_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.tags_tree.bind("<<TreeviewSelect>>", self._on_tag_selected)

    def _build_health_tab(self) -> None:
        tab = ttk.Frame(self.notebook, style="TFrame", padding=8)
        self.notebook.add(tab, text="Health")

        ttk.Label(
            tab,
            text="Orphans (click to open) • Ghosts (click to create)",
            style="Muted.TLabel",
            wraplength=240,
        ).pack(anchor=tk.W, pady=(0, 6))

        health_frame = ttk.Frame(tab, style="TFrame")
        health_frame.pack(fill=tk.BOTH, expand=True)

        self.health_tree = ttk.Treeview(health_frame, show="tree", selectmode="browse")
        self.health_tree.tag_configure("orphan", foreground=COLORS["accent_amber"])
        self.health_tree.tag_configure("ghost", foreground=COLORS["accent_indigo"])
        self.health_tree.tag_configure("section", font=FONTS["ui_bold"], foreground=COLORS["text_primary"])

        health_scroll = ttk.Scrollbar(health_frame, orient=tk.VERTICAL, command=self.health_tree.yview)
        self.health_tree.configure(yscrollcommand=health_scroll.set)

        self.health_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        health_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.health_tree.bind("<<TreeviewSelect>>", self._on_health_item_select)

    def update_vault(self, notes: dict[str, NoteDocument], graph: VaultGraph) -> None:
        """Refresh all 3 sidebar tabs with the latest indexed notes and graph."""
        self._notes = notes
        self._graph = graph
        self._populate_tags()
        self._populate_health()
        self._apply_note_filter(notify_graph=False)

    def select_active_note(self, note_id: str | None) -> None:
        """Highlight the currently open note inside the Notes tree."""
        self._active_note_id = note_id
        if note_id and note_id in self._note_to_tree_item:
            item_id = self._note_to_tree_item[note_id]
            if self.notes_tree.exists(item_id):
                self.notes_tree.selection_set(item_id)
                self.notes_tree.see(item_id)

    def clear_filters(self) -> None:
        """Clear search text and active tag filter."""
        self._active_tag_filter = None
        if self.search_var.get():
            self.search_var.set("")
        else:
            self._apply_note_filter()
        for sel in self.tags_tree.selection():
            self.tags_tree.selection_remove(sel)

    def _populate_notes_tree(self, visible_notes: list[NoteDocument]) -> None:
        self.notes_tree.delete(*self.notes_tree.get_children())
        self._tree_item_to_note.clear()
        self._note_to_tree_item.clear()

        folder_items: dict[str, str] = {}

        def ensure_folder(folder_path: str) -> str:
            if not folder_path:
                return ""
            if folder_path in folder_items:
                return folder_items[folder_path]
            parts = folder_path.split("/")
            parent_id = ""
            accum = ""
            for part in parts:
                accum = f"{accum}/{part}" if accum else part
                if accum not in folder_items:
                    fid = self.notes_tree.insert(parent_id, tk.END, text=f"📁 {part}", open=True)
                    folder_items[accum] = fid
                parent_id = folder_items[accum]
            return parent_id

        ordered = sorted(visible_notes, key=lambda d: (d.folder.lower(), d.title.lower()))
        for doc in ordered:
            parent_id = ensure_folder(doc.folder)
            item_id = self.notes_tree.insert(parent_id, tk.END, text=f"📄 {doc.title}")
            self._tree_item_to_note[item_id] = doc.note_id
            self._note_to_tree_item[doc.note_id] = item_id

        if self._active_note_id and self._active_note_id in self._note_to_tree_item:
            self.notes_tree.selection_set(self._note_to_tree_item[self._active_note_id])

    def _populate_tags(self) -> None:
        self.tags_tree.delete(*self.tags_tree.get_children())
        counts: Counter[str] = Counter()
        for doc in self._notes.values():
            for tag in doc.tags:
                counts[tag] += 1

        for tag, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
            self.tags_tree.insert("", tk.END, iid=f"tag::{tag}", text=f"#{tag}", values=(count,))

    def _populate_health(self) -> None:
        self.health_tree.delete(*self.health_tree.get_children())
        self._health_item_map.clear()
        if self._graph is None:
            return

        orphans = sorted(
            (n for n in self._graph.nodes.values() if not n.is_ghost and n.total_degree == 0),
            key=lambda n: n.label.lower(),
        )
        ghosts = sorted(
            (n for n in self._graph.nodes.values() if n.is_ghost),
            key=lambda n: n.label.lower(),
        )

        orphan_root = self.health_tree.insert(
            "", tk.END, text=f"Orphan Notes ({len(orphans)})", open=True, tags=("section",)
        )
        if not orphans:
            self.health_tree.insert(orphan_root, tk.END, text="No orphan notes — well connected!")
        else:
            for node in orphans:
                item_id = self.health_tree.insert(
                    orphan_root, tk.END, text=f"○ {node.label}", tags=("orphan",)
                )
                self._health_item_map[item_id] = ("orphan", node.node_id)

        ghost_root = self.health_tree.insert(
            "", tk.END, text=f"Ghost Links ({len(ghosts)})", open=True, tags=("section",)
        )
        if not ghosts:
            self.health_tree.insert(ghost_root, tk.END, text="No unresolved ghost links.")
        else:
            for node in ghosts:
                item_id = self.health_tree.insert(
                    ghost_root, tk.END, text=f"◌ {node.label} (+ create)", tags=("ghost",)
                )
                self._health_item_map[item_id] = ("ghost", node.label)

    def _apply_note_filter(self, notify_graph: bool = True) -> None:
        query = self.search_var.get().strip()
        if not query and not self._active_tag_filter:
            self.filter_banner_var.set(f"All notes ({len(self._notes)})")
            self._populate_notes_tree(list(self._notes.values()))
            if notify_graph:
                self._on_highlight_nodes(set())
            return

        results = search_vault(query, self._notes, tag_filter=self._active_tag_filter)
        matched_ids = {r.note_id for r in results}
        matched_docs = [self._notes[r.note_id] for r in results if r.note_id in self._notes]

        filter_desc = []
        if self._active_tag_filter:
            filter_desc.append(f"#{self._active_tag_filter}")
        if query:
            filter_desc.append(f'"{query}"')
        self.filter_banner_var.set(f"Filter: {' + '.join(filter_desc)} ({len(matched_docs)} matches)")

        self._populate_notes_tree(matched_docs)
        if notify_graph:
            self._on_highlight_nodes(matched_ids)

    def _on_note_tree_select(self, _event: tk.Event[tk.Misc]) -> None:
        selection = self.notes_tree.selection()
        if not selection:
            return
        note_id = self._tree_item_to_note.get(selection[0])
        if note_id and note_id != self._active_note_id:
            self._active_note_id = note_id
            self._on_select_note(note_id)

    def _on_tag_selected(self, _event: tk.Event[tk.Misc]) -> None:
        selection = self.tags_tree.selection()
        if not selection:
            return
        iid = selection[0]
        if iid.startswith("tag::"):
            self._active_tag_filter = iid[5:]
            self._apply_note_filter(notify_graph=True)

    def _on_health_item_select(self, _event: tk.Event[tk.Misc]) -> None:
        selection = self.health_tree.selection()
        if not selection:
            return
        entry = self._health_item_map.get(selection[0])
        if not entry:
            return
        kind, value = entry
        if kind == "orphan":
            self._on_select_note(value)
        elif kind == "ghost":
            self._on_create_ghost(value)
