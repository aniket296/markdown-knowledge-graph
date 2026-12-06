"""Bottom-right Backlinks & Unlinked Mentions drawer with 1-click WikiLink conversion."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from src.gui.styles import COLORS, FONTS
from src.models.note_model import BacklinkMatch, UnlinkedMention


class BacklinksPane(ttk.Frame):
    """Displays incoming Backlinks and Unlinked Mentions with 1-click [[WikiLink]] conversion."""

    def __init__(
        self,
        parent: tk.Misc,
        on_open_backlink: Callable[[str, int], None],
        on_link_mention: Callable[[UnlinkedMention], None],
    ) -> None:
        super().__init__(parent, style="TFrame")
        self._on_open_backlink = on_open_backlink
        self._on_link_mention = on_link_mention
        self._backlinks: list[BacklinkMatch] = []
        self._mentions: list[UnlinkedMention] = []

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self._build_backlinks_tab()
        self._build_mentions_tab()

    def _build_backlinks_tab(self) -> None:
        self.backlinks_tab = ttk.Frame(self.notebook, style="TFrame", padding=6)
        self.notebook.add(self.backlinks_tab, text="Incoming Backlinks (0)")

        self.bl_canvas = tk.Canvas(
            self.backlinks_tab,
            bg=COLORS["bg_surface"],
            highlightthickness=0,
            bd=0,
        )
        bl_scroll = ttk.Scrollbar(self.backlinks_tab, orient=tk.VERTICAL, command=self.bl_canvas.yview)
        self.bl_inner = ttk.Frame(self.bl_canvas, style="TFrame")
        self.bl_window = self.bl_canvas.create_window((0, 0), window=self.bl_inner, anchor=tk.NW)

        self.bl_inner.bind(
            "<Configure>",
            lambda _e: self.bl_canvas.configure(scrollregion=self.bl_canvas.bbox("all")),
        )
        self.bl_canvas.bind(
            "<Configure>",
            lambda e: self.bl_canvas.itemconfigure(self.bl_window, width=e.width),
        )
        self.bl_canvas.configure(yscrollcommand=bl_scroll.set)

        self.bl_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        bl_scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def _build_mentions_tab(self) -> None:
        self.mentions_tab = ttk.Frame(self.notebook, style="TFrame", padding=6)
        self.notebook.add(self.mentions_tab, text="Unlinked Mentions (0)")

        self.um_canvas = tk.Canvas(
            self.mentions_tab,
            bg=COLORS["bg_surface"],
            highlightthickness=0,
            bd=0,
        )
        um_scroll = ttk.Scrollbar(self.mentions_tab, orient=tk.VERTICAL, command=self.um_canvas.yview)
        self.um_inner = ttk.Frame(self.um_canvas, style="TFrame")
        self.um_window = self.um_canvas.create_window((0, 0), window=self.um_inner, anchor=tk.NW)

        self.um_inner.bind(
            "<Configure>",
            lambda _e: self.um_canvas.configure(scrollregion=self.um_canvas.bbox("all")),
        )
        self.um_canvas.bind(
            "<Configure>",
            lambda e: self.um_canvas.itemconfigure(self.um_window, width=e.width),
        )
        self.um_canvas.configure(yscrollcommand=um_scroll.set)

        self.um_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        um_scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def update_relations(
        self,
        backlinks: list[BacklinkMatch],
        unlinked_mentions: list[UnlinkedMention],
    ) -> None:
        """Refresh both Incoming Backlinks and Unlinked Mentions lists."""
        self._backlinks = list(backlinks)
        self._mentions = list(unlinked_mentions)

        self.notebook.tab(0, text=f"Incoming Backlinks ({len(self._backlinks)})")
        self.notebook.tab(1, text=f"Unlinked Mentions ({len(self._mentions)})")

        self._render_backlinks()
        self._render_mentions()

    def _render_backlinks(self) -> None:
        for child in self.bl_inner.winfo_children():
            child.destroy()

        if not self._backlinks:
            ttk.Label(
                self.bl_inner,
                text="No incoming backlinks to this note yet.",
                style="Muted.TLabel",
                padding=8,
            ).pack(anchor=tk.W)
            return

        for match in self._backlinks:
            card = ttk.Frame(self.bl_inner, style="Card.TFrame", padding=(10, 7))
            card.pack(fill=tk.X, pady=(0, 6))

            top = ttk.Frame(card, style="Card.TFrame")
            top.pack(fill=tk.X)

            title_lbl = ttk.Label(
                top,
                text=f"↗ {match.source_title}",
                style="Accent.TLabel",
                cursor="hand2",
            )
            title_lbl.pack(side=tk.LEFT)

            line_lbl = ttk.Label(
                top,
                text=f"Line {match.line_number}",
                style="CardMuted.TLabel",
            )
            line_lbl.pack(side=tk.RIGHT)

            snippet_lbl = ttk.Label(
                card,
                text=match.context_snippet,
                style="CardMuted.TLabel",
                wraplength=340,
                cursor="hand2",
            )
            snippet_lbl.pack(anchor=tk.W, pady=(3, 0))

            for widget in (card, title_lbl, snippet_lbl):
                widget.bind(
                    "<Button-1>",
                    lambda _e, sid=match.source_note_id, ln=match.line_number: self._on_open_backlink(sid, ln),
                )

    def _render_mentions(self) -> None:
        for child in self.um_inner.winfo_children():
            child.destroy()

        if not self._mentions:
            ttk.Label(
                self.um_inner,
                text="No unlinked plain-text mentions found in other notes.",
                style="Muted.TLabel",
                padding=8,
            ).pack(anchor=tk.W)
            return

        for mention in self._mentions:
            card = ttk.Frame(self.um_inner, style="Card.TFrame", padding=(10, 7))
            card.pack(fill=tk.X, pady=(0, 6))

            top = ttk.Frame(card, style="Card.TFrame")
            top.pack(fill=tk.X)

            title_lbl = ttk.Label(
                top,
                text=f"{mention.source_title}  (L{mention.line_number})",
                style="Card.TLabel",
                font=FONTS["ui_bold"],
                cursor="hand2",
            )
            title_lbl.pack(side=tk.LEFT)
            title_lbl.bind(
                "<Button-1>",
                lambda _e, sid=mention.source_note_id, ln=mention.line_number: self._on_open_backlink(sid, ln),
            )

            ttk.Button(
                top,
                text="🔗 Link",
                style="SmallAccent.TButton",
                command=lambda m=mention: self._on_link_mention(m),
            ).pack(side=tk.RIGHT)

            ttk.Label(
                card,
                text=mention.context_snippet,
                style="CardMuted.TLabel",
                wraplength=340,
            ).pack(anchor=tk.W, pady=(4, 0))
