"""Keyboard-first Ctrl+K fuzzy Quick Switcher modal dialog."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from src.core.search_engine import SearchResult, fuzzy_search_titles
from src.gui.styles import COLORS, FONTS
from src.models.note_model import NoteDocument


class QuickSwitcherDialog(tk.Toplevel):
    """Modal fuzzy note switcher supporting Up/Down navigation, Enter to open/create, Esc to close."""

    def __init__(
        self,
        parent: tk.Misc,
        notes: dict[str, NoteDocument],
        on_select_note: Callable[[str], None],
        on_create_note: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._notes = notes
        self._on_select_note = on_select_note
        self._on_create_note = on_create_note
        self._results: list[SearchResult] = []
        self._create_option_title: str | None = None

        self.title("Quick Switcher")
        self.configure(bg=COLORS["bg_elevated"])
        self.transient(parent.winfo_toplevel())
        self.resizable(False, False)

        width, height = 560, 380
        parent_root = parent.winfo_toplevel()
        px = parent_root.winfo_rootx() + max(20, (parent_root.winfo_width() - width) // 2)
        py = parent_root.winfo_rooty() + 80
        self.geometry(f"{width}x{height}+{px}+{py}")

        container = ttk.Frame(self, style="Card.TFrame", padding=14)
        container.pack(fill=tk.BOTH, expand=True)

        header = ttk.Label(
            container,
            text="Jump to note or type a new title to create...",
            style="CardMuted.TLabel",
        )
        header.pack(anchor=tk.W, pady=(0, 6))

        self.query_var = tk.StringVar()
        self.entry = ttk.Entry(container, textvariable=self.query_var, font=FONTS["ui_heading"])
        self.entry.pack(fill=tk.X, pady=(0, 10))

        list_frame = ttk.Frame(container, style="Card.TFrame")
        list_frame.pack(fill=tk.BOTH, expand=True)

        self.listbox = tk.Listbox(
            list_frame,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            selectbackground=COLORS["bg_selected"],
            selectforeground=COLORS["accent_cyan"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent_cyan"],
            relief=tk.FLAT,
            font=FONTS["ui"],
            activestyle="none",
        )
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=scrollbar.set)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        footer = ttk.Label(
            container,
            text="↑/↓ Navigate   •   Enter Open/Create   •   Esc Dismiss",
            style="CardMuted.TLabel",
        )
        footer.pack(anchor=tk.W, pady=(8, 0))

        # Bindings
        self.query_var.trace_add("write", lambda *_: self._refresh_results())
        self.entry.bind("<Down>", self._move_selection_down)
        self.entry.bind("<Up>", self._move_selection_up)
        self.entry.bind("<Return>", self._confirm_selection)
        self.listbox.bind("<Double-Button-1>", self._confirm_selection)
        self.listbox.bind("<Return>", self._confirm_selection)
        self.bind("<Escape>", self._dismiss)
        self.entry.bind("<Escape>", self._dismiss)
        self.listbox.bind("<Escape>", self._dismiss)

        self._refresh_results()
        self.grab_set()
        self.entry.focus_set()

    def _refresh_results(self) -> None:
        query = self.query_var.get().strip()
        self._results = fuzzy_search_titles(query, self._notes, limit=25)
        self._create_option_title = None

        self.listbox.delete(0, tk.END)
        for res in self._results:
            tags_str = ("  " + " ".join(f"#{t}" for t in res.tags[:3])) if res.tags else ""
            folder_str = f"  [{res.match_snippet}]" if res.match_snippet else ""
            self.listbox.insert(tk.END, f"  {res.title}{folder_str}{tags_str}")

        # Offer create-note option when query has no exact title match
        has_exact = any(r.title.lower() == query.lower() for r in self._results)
        if query and not has_exact:
            self._create_option_title = query
            self.listbox.insert(tk.END, f'  + Create new note "{query}"')

        if self.listbox.size() > 0:
            self.listbox.selection_clear(0, tk.END)
            self.listbox.selection_set(0)
            self.listbox.activate(0)

    def _move_selection_down(self, _event: tk.Event[tk.Misc]) -> str:
        count = self.listbox.size()
        if count == 0:
            return "break"
        sel = self.listbox.curselection()
        next_idx = 0 if not sel else min(count - 1, sel[0] + 1)
        self.listbox.selection_clear(0, tk.END)
        self.listbox.selection_set(next_idx)
        self.listbox.activate(next_idx)
        self.listbox.see(next_idx)
        return "break"

    def _move_selection_up(self, _event: tk.Event[tk.Misc]) -> str:
        count = self.listbox.size()
        if count == 0:
            return "break"
        sel = self.listbox.curselection()
        prev_idx = 0 if not sel else max(0, sel[0] - 1)
        self.listbox.selection_clear(0, tk.END)
        self.listbox.selection_set(prev_idx)
        self.listbox.activate(prev_idx)
        self.listbox.see(prev_idx)
        return "break"

    def _confirm_selection(self, _event: tk.Event[tk.Misc]) -> str:
        sel = self.listbox.curselection()
        if not sel:
            query = self.query_var.get().strip()
            if query:
                self.destroy()
                self._on_create_note(query)
            return "break"

        idx = sel[0]
        if idx < len(self._results):
            note_id = self._results[idx].note_id
            self.destroy()
            self._on_select_note(note_id)
        elif self._create_option_title:
            title = self._create_option_title
            self.destroy()
            self._on_create_note(title)
        return "break"

    def _dismiss(self, _event: tk.Event[tk.Misc] | None = None) -> str:
        """Close the Quick Switcher modal cleanly."""
        self.destroy()
        return "break"
