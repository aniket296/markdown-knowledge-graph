"""Midnight-Indigo & Cyan PKM studio theme and typography tokens for Tkinter/TTK."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

COLORS = {
    "bg_canvas": "#0B1120",        # Deep canvas background
    "bg_surface": "#111827",       # Sidebar & editor surface
    "bg_elevated": "#1E293B",      # Elevated cards, toolbar, inputs
    "bg_hover": "#273549",         # Hover / subtle highlight
    "bg_selected": "#1E3A5F",      # Selected tree/list row
    "border": "#334155",           # Crisp subtle divider
    "accent_cyan": "#06B6D4",      # Primary cyan accent
    "accent_cyan_hover": "#22D3EE",
    "accent_indigo": "#818CF8",    # Secondary indigo accent
    "accent_amber": "#F59E0B",     # Ghost / orphan / search highlight
    "accent_emerald": "#10B981",   # Success / save indicator
    "text_primary": "#F8FAFC",     # Primary text
    "text_secondary": "#CBD5E1",   # Body secondary text
    "text_muted": "#94A3B8",       # Muted metadata text
    "edge_solid": "#475569",       # Standard graph edge
    "edge_ghost": "#334155",       # Ghost link dashed edge
    "edge_active": "#22D3EE",      # Highlighted connected edge
}

FOLDER_PALETTE = [
    "#38BDF8",  # Sky
    "#818CF8",  # Indigo
    "#34D399",  # Emerald
    "#F472B6",  # Pink
    "#A78BFA",  # Violet
    "#2DD4BF",  # Teal
    "#FB923C",  # Orange
]

FONTS = {
    "ui": ("Segoe UI", 10),
    "ui_bold": ("Segoe UI", 10, "bold"),
    "ui_small": ("Segoe UI", 9),
    "ui_heading": ("Segoe UI", 11, "bold"),
    "editor": ("Consolas", 11),
    "editor_bold": ("Consolas", 11, "bold"),
    "editor_h1": ("Segoe UI", 15, "bold"),
    "editor_h2": ("Segoe UI", 13, "bold"),
    "editor_h3": ("Segoe UI", 11, "bold"),
    "mono_small": ("Consolas", 9),
}


def folder_color(folder: str) -> str:
    """Return a deterministic accent color for a top-level vault folder."""
    if not folder:
        return COLORS["accent_cyan"]
    top_folder = folder.split("/", 1)[0].lower()
    idx = sum(ord(ch) for ch in top_folder) % len(FOLDER_PALETTE)
    return FOLDER_PALETTE[idx]


def apply_theme(root: tk.Tk) -> ttk.Style:
    """Configure the global Midnight-Indigo & Cyan TTK theme on root."""
    root.configure(bg=COLORS["bg_canvas"])

    style = ttk.Style(root)
    style.theme_use("clam")

    # Base widget defaults
    style.configure(
        ".",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        fieldbackground=COLORS["bg_elevated"],
        font=FONTS["ui"],
        bordercolor=COLORS["border"],
        darkcolor=COLORS["bg_canvas"],
        lightcolor=COLORS["bg_elevated"],
        troughcolor=COLORS["bg_canvas"],
        focuscolor=COLORS["accent_cyan"],
    )

    # Frames
    style.configure("TFrame", background=COLORS["bg_surface"])
    style.configure("Canvas.TFrame", background=COLORS["bg_canvas"])
    style.configure("Card.TFrame", background=COLORS["bg_elevated"])
    style.configure("Toolbar.TFrame", background=COLORS["bg_elevated"])
    style.configure("StatusBar.TFrame", background=COLORS["bg_elevated"])

    # Labels
    style.configure("TLabel", background=COLORS["bg_surface"], foreground=COLORS["text_primary"], font=FONTS["ui"])
    style.configure("Muted.TLabel", background=COLORS["bg_surface"], foreground=COLORS["text_muted"], font=FONTS["ui_small"])
    style.configure("Card.TLabel", background=COLORS["bg_elevated"], foreground=COLORS["text_primary"], font=FONTS["ui"])
    style.configure("CardMuted.TLabel", background=COLORS["bg_elevated"], foreground=COLORS["text_muted"], font=FONTS["ui_small"])
    style.configure("Heading.TLabel", background=COLORS["bg_elevated"], foreground=COLORS["text_primary"], font=FONTS["ui_heading"])
    style.configure("Accent.TLabel", background=COLORS["bg_elevated"], foreground=COLORS["accent_cyan"], font=FONTS["ui_bold"])
    style.configure("Status.TLabel", background=COLORS["bg_elevated"], foreground=COLORS["text_secondary"], font=FONTS["ui_small"])

    # Buttons
    style.configure(
        "TButton",
        background=COLORS["bg_elevated"],
        foreground=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        padding=(10, 5),
        font=FONTS["ui"],
        relief="flat",
    )
    style.map(
        "TButton",
        background=[("active", COLORS["bg_hover"]), ("pressed", COLORS["bg_selected"])],
        foreground=[("disabled", COLORS["text_muted"])],
    )

    style.configure(
        "Primary.TButton",
        background=COLORS["accent_cyan"],
        foreground=COLORS["bg_canvas"],
        bordercolor=COLORS["accent_cyan"],
        padding=(10, 5),
        font=FONTS["ui_bold"],
        relief="flat",
    )
    style.map(
        "Primary.TButton",
        background=[("active", COLORS["accent_cyan_hover"]), ("pressed", COLORS["accent_cyan"])],
        foreground=[("active", COLORS["bg_canvas"])],
    )

    style.configure(
        "Toolbar.TButton",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        padding=(9, 4),
        font=FONTS["ui_small"],
        relief="flat",
    )
    style.map(
        "Toolbar.TButton",
        background=[("active", COLORS["bg_hover"]), ("pressed", COLORS["bg_selected"])],
    )

    style.configure(
        "SmallAccent.TButton",
        background=COLORS["bg_selected"],
        foreground=COLORS["accent_cyan"],
        bordercolor=COLORS["accent_cyan"],
        padding=(7, 2),
        font=FONTS["ui_small"],
        relief="flat",
    )
    style.map(
        "SmallAccent.TButton",
        background=[("active", COLORS["accent_cyan"])],
        foreground=[("active", COLORS["bg_canvas"])],
    )

    # Entry & Combobox
    style.configure(
        "TEntry",
        fieldbackground=COLORS["bg_canvas"],
        foreground=COLORS["text_primary"],
        insertcolor=COLORS["accent_cyan"],
        bordercolor=COLORS["border"],
        padding=(6, 4),
    )
    style.map("TEntry", bordercolor=[("focus", COLORS["accent_cyan"])])

    style.configure(
        "TCombobox",
        fieldbackground=COLORS["bg_canvas"],
        background=COLORS["bg_elevated"],
        foreground=COLORS["text_primary"],
        arrowcolor=COLORS["accent_cyan"],
        bordercolor=COLORS["border"],
        padding=(6, 4),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", COLORS["bg_canvas"])],
        foreground=[("readonly", COLORS["text_primary"])],
        selectbackground=[("readonly", COLORS["bg_selected"])],
        selectforeground=[("readonly", COLORS["text_primary"])],
    )

    # Notebook
    style.configure("TNotebook", background=COLORS["bg_surface"], borderwidth=0, tabmargins=(2, 2, 2, 0))
    style.configure(
        "TNotebook.Tab",
        background=COLORS["bg_elevated"],
        foreground=COLORS["text_muted"],
        padding=(12, 6),
        font=FONTS["ui_small"],
        borderwidth=0,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLORS["bg_surface"]), ("active", COLORS["bg_hover"])],
        foreground=[("selected", COLORS["accent_cyan"]), ("active", COLORS["text_primary"])],
    )

    # Treeview
    style.configure(
        "Treeview",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        fieldbackground=COLORS["bg_surface"],
        borderwidth=0,
        rowheight=26,
        font=FONTS["ui"],
    )
    style.map(
        "Treeview",
        background=[("selected", COLORS["bg_selected"])],
        foreground=[("selected", COLORS["accent_cyan"])],
    )
    style.configure(
        "Treeview.Heading",
        background=COLORS["bg_elevated"],
        foreground=COLORS["text_muted"],
        font=FONTS["ui_small"],
        borderwidth=0,
    )

    # PanedWindow & Separators
    style.configure("TPanedwindow", background=COLORS["bg_canvas"])
    style.configure("Sash", sashthickness=5, gripcount=0, background=COLORS["border"])
    style.configure("TSeparator", background=COLORS["border"])

    # Scrollbars
    style.configure(
        "Vertical.TScrollbar",
        background=COLORS["bg_elevated"],
        troughcolor=COLORS["bg_surface"],
        arrowcolor=COLORS["text_muted"],
        bordercolor=COLORS["bg_surface"],
        width=11,
    )
    style.map("Vertical.TScrollbar", background=[("active", COLORS["border"])])

    style.configure(
        "Horizontal.TScrollbar",
        background=COLORS["bg_elevated"],
        troughcolor=COLORS["bg_surface"],
        arrowcolor=COLORS["text_muted"],
        bordercolor=COLORS["bg_surface"],
        width=11,
    )
    style.map("Horizontal.TScrollbar", background=[("active", COLORS["border"])])

    return style
