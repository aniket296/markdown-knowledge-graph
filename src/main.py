"""Application entry point with Windows High-DPI awareness."""

from __future__ import annotations

import ctypes
import sys
import tkinter as tk

from src.gui.app import KnowledgeGraphApp
from src.utils.config import load_env_config
from src.utils.logger import setup_logger


def enable_windows_high_dpi() -> None:
    """Enable per-monitor / system DPI awareness on Windows 10/11 for crisp rendering."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


def main() -> None:
    """Launch the Local Markdown Knowledge Base & Graph Visualizer desktop studio."""
    load_env_config()
    setup_logger()
    enable_windows_high_dpi()

    root = tk.Tk()
    app = KnowledgeGraphApp(root)
    app.load_initial_vault()
    root.mainloop()


if __name__ == "__main__":
    main()
