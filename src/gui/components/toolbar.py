"""Top PKM Studio toolbar with vault actions, Quick Switcher, and graph controls."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from src.gui.styles import COLORS

GRAPH_MODES = ("Global Graph", "Local 1-Hop", "Local 2-Hop")


class StudioToolbar(ttk.Frame):
    """Grouped top studio toolbar for vault management, navigation, and graph controls."""

    def __init__(
        self,
        parent: tk.Misc,
        on_open_vault: Callable[[], None],
        on_load_demo: Callable[[], None],
        on_new_note: Callable[[], None],
        on_daily_note: Callable[[], None],
        on_quick_switcher: Callable[[], None],
        on_graph_mode_change: Callable[[str], None],
        on_relayout: Callable[[], None],
        on_reset_zoom: Callable[[], None],
    ) -> None:
        super().__init__(parent, style="Toolbar.TFrame", padding=(10, 7))
        self._on_graph_mode_change = on_graph_mode_change
        self.graph_mode_var = tk.StringVar(value=GRAPH_MODES[0])

        # Left group: Vault actions
        vault_group = ttk.Frame(self, style="Toolbar.TFrame")
        vault_group.pack(side=tk.LEFT, fill=tk.Y)

        ttk.Button(
            vault_group,
            text="Open Vault...",
            style="Toolbar.TButton",
            command=on_open_vault,
        ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(
            vault_group,
            text="Load Demo Vault",
            style="Toolbar.TButton",
            command=on_load_demo,
        ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(
            vault_group,
            text="+ New Note",
            style="Primary.TButton",
            command=on_new_note,
        ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(
            vault_group,
            text="📅 Daily Note",
            style="Toolbar.TButton",
            command=on_daily_note,
        ).pack(side=tk.LEFT, padx=(0, 8))

        ttk.Separator(self, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6, pady=2)

        # Center group: Navigation
        nav_group = ttk.Frame(self, style="Toolbar.TFrame")
        nav_group.pack(side=tk.LEFT, fill=tk.Y)

        ttk.Button(
            nav_group,
            text="🔍 Quick Switcher (Ctrl+K)",
            style="Toolbar.TButton",
            command=on_quick_switcher,
        ).pack(side=tk.LEFT, padx=(0, 6))

        # Right group: Graph controls
        graph_group = ttk.Frame(self, style="Toolbar.TFrame")
        graph_group.pack(side=tk.RIGHT, fill=tk.Y)

        ttk.Label(graph_group, text="Graph:", style="CardMuted.TLabel").pack(side=tk.LEFT, padx=(0, 6))

        self.mode_combo = ttk.Combobox(
            graph_group,
            textvariable=self.graph_mode_var,
            values=GRAPH_MODES,
            state="readonly",
            width=14,
        )
        self.mode_combo.pack(side=tk.LEFT, padx=(0, 6))
        self.mode_combo.bind("<<ComboboxSelected>>", self._handle_mode_selected)

        ttk.Button(
            graph_group,
            text="Re-Layout Physics",
            style="Toolbar.TButton",
            command=on_relayout,
        ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(
            graph_group,
            text="Reset Zoom",
            style="Toolbar.TButton",
            command=on_reset_zoom,
        ).pack(side=tk.LEFT)

        # Subtle bottom accent border line
        border = tk.Frame(self, height=1, bg=COLORS["border"])
        border.place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")

    def _handle_mode_selected(self, _event: tk.Event[tk.Misc]) -> None:
        self._on_graph_mode_change(self.graph_mode_var.get())

    def set_graph_mode(self, mode: str) -> None:
        """Programmatically update the selected graph mode."""
        if mode in GRAPH_MODES:
            self.graph_mode_var.set(mode)
