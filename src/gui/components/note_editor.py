"""Markdown Note Editor with syntax tinting, [[WikiLink]] autocomplete, and Ctrl+Click navigation."""

from __future__ import annotations

import re
import tkinter as tk
from tkinter import ttk
from typing import Callable

from src.core.vault_indexer import INLINE_TAG_PATTERN, WIKILINK_PATTERN, WORD_PATTERN
from src.gui.styles import COLORS, FONTS
from src.models.note_model import NoteDocument

_HEADING_RE = re.compile(r"^(#{1,3})\s+.+$")
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")


class NoteEditor(ttk.Frame):
    """Center Markdown editor pane with live syntax tinting, autocomplete, and debounced auto-save."""

    def __init__(
        self,
        parent: tk.Misc,
        on_save_content: Callable[[str, str], None],
        on_navigate_wikilink: Callable[[str], None],
        debounce_ms: int = 300,
    ) -> None:
        super().__init__(parent, style="TFrame")
        self._on_save_content = on_save_content
        self._on_navigate_wikilink = on_navigate_wikilink
        self._debounce_ms = max(50, debounce_ms)

        self._current_note: NoteDocument | None = None
        self._vault_titles: list[str] = []
        self._is_loading = False
        self._dirty = False
        self._debounce_job: str | None = None

        self._popup: tk.Toplevel | None = None
        self._popup_listbox: tk.Listbox | None = None
        self._popup_candidates: list[str] = []

        self._build_ui()
        self._configure_syntax_tags()
        self._bind_events()

    def _build_ui(self) -> None:
        # Header bar
        header = ttk.Frame(self, style="Card.TFrame", padding=(12, 8))
        header.pack(side=tk.TOP, fill=tk.X)

        title_col = ttk.Frame(header, style="Card.TFrame")
        title_col.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.title_var = tk.StringVar(value="No Note Selected")
        self.breadcrumb_var = tk.StringVar(value="Open a note from the sidebar or press Ctrl+K")
        ttk.Label(title_col, textvariable=self.title_var, style="Heading.TLabel").pack(anchor=tk.W)
        ttk.Label(title_col, textvariable=self.breadcrumb_var, style="CardMuted.TLabel").pack(anchor=tk.W)

        meta_col = ttk.Frame(header, style="Card.TFrame")
        meta_col.pack(side=tk.RIGHT)

        self.word_count_var = tk.StringVar(value="0 words")
        ttk.Label(meta_col, textvariable=self.word_count_var, style="CardMuted.TLabel").pack(
            side=tk.LEFT, padx=(0, 10)
        )

        self.save_btn = ttk.Button(
            meta_col,
            text="Save (Ctrl+S)",
            style="SmallAccent.TButton",
            command=self.save_now,
        )
        self.save_btn.pack(side=tk.LEFT)

        # Editor body
        body = ttk.Frame(self, style="TFrame")
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.text = tk.Text(
            body,
            wrap=tk.WORD,
            undo=True,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            insertbackground=COLORS["accent_cyan"],
            selectbackground=COLORS["bg_selected"],
            selectforeground=COLORS["text_primary"],
            relief=tk.FLAT,
            borderwidth=0,
            padx=18,
            pady=14,
            spacing1=3,
            spacing3=3,
            font=FONTS["editor"],
        )
        v_scroll = ttk.Scrollbar(body, orient=tk.VERTICAL, command=self.text.yview)
        self.text.configure(yscrollcommand=v_scroll.set)

        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def _configure_syntax_tags(self) -> None:
        self.text.tag_configure("frontmatter", foreground=COLORS["text_muted"])
        self.text.tag_configure("h1", foreground=COLORS["text_primary"], font=FONTS["editor_h1"])
        self.text.tag_configure("h2", foreground=COLORS["accent_cyan"], font=FONTS["editor_h2"])
        self.text.tag_configure("h3", foreground=COLORS["accent_indigo"], font=FONTS["editor_h3"])
        self.text.tag_configure(
            "wikilink",
            foreground=COLORS["accent_cyan"],
            underline=True,
            font=FONTS["editor_bold"],
        )
        self.text.tag_configure("tag", foreground=COLORS["accent_indigo"], font=FONTS["editor_bold"])
        self.text.tag_configure(
            "code",
            foreground=COLORS["accent_amber"],
            background=COLORS["bg_elevated"],
            font=FONTS["editor"],
        )
        self.text.tag_configure("highlight_line", background=COLORS["bg_selected"])

    def _bind_events(self) -> None:
        self.text.bind("<KeyRelease>", self._on_key_release)
        self.text.bind("<KeyPress>", self._on_key_press)
        self.text.bind("<Control-s>", self._handle_save_shortcut)
        self.text.bind("<Control-S>", self._handle_save_shortcut)
        self.text.bind("<Control-Button-1>", self._on_ctrl_click)
        self.text.bind("<Button-1>", lambda _e: self._hide_autocomplete())
        self.text.bind("<FocusOut>", lambda _e: self._hide_autocomplete())

    def set_vault_titles(self, titles: list[str]) -> None:
        """Update known vault note titles used by [[WikiLink]] autocomplete."""
        self._vault_titles = sorted(set(titles), key=str.lower)

    def load_note(self, note: NoteDocument) -> None:
        """Load a NoteDocument into the editor and apply syntax tinting."""
        if self._dirty and self._current_note is not None:
            self.save_now()

        self._cancel_debounce()
        self._hide_autocomplete()
        self._is_loading = True
        self._current_note = note
        self._dirty = False

        self.title_var.set(note.title)
        folder_label = note.folder if note.folder else "Vault Root"
        self.breadcrumb_var.set(f"{folder_label}  /  {note.relative_path}")

        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", note.raw_content)
        self.text.edit_reset()

        self._update_word_count(note.raw_content)
        self.apply_syntax_highlighting()
        self._is_loading = False

    def clear_editor(self) -> None:
        """Reset the editor to an empty state."""
        self._cancel_debounce()
        self._hide_autocomplete()
        self._current_note = None
        self._dirty = False
        self.title_var.set("No Note Selected")
        self.breadcrumb_var.set("Open a note from the sidebar or press Ctrl+K")
        self.word_count_var.set("0 words")
        self.text.delete("1.0", tk.END)

    def get_content(self) -> str:
        """Return current raw Markdown text (without Tk's trailing sentinel newline)."""
        return self.text.get("1.0", "end-1c")

    def jump_to_line(self, line_number: int) -> None:
        """Scroll to and briefly highlight a 1-based line number in the editor."""
        if line_number < 1:
            return
        index = f"{line_number}.0"
        self.text.mark_set(tk.INSERT, index)
        self.text.see(index)
        self.text.tag_remove("highlight_line", "1.0", tk.END)
        self.text.tag_add("highlight_line", index, f"{line_number}.end")
        self.text.after(1400, lambda: self.text.tag_remove("highlight_line", "1.0", tk.END))
        self.text.focus_set()

    def save_now(self) -> None:
        """Immediately persist current content via the save callback."""
        self._cancel_debounce()
        if self._current_note is None:
            return
        content = self.get_content()
        self._dirty = False
        self._on_save_content(self._current_note.note_id, content)

    def _handle_save_shortcut(self, _event: tk.Event[tk.Misc]) -> str:
        self.save_now()
        return "break"

    def _cancel_debounce(self) -> None:
        if self._debounce_job is not None:
            try:
                self.after_cancel(self._debounce_job)
            except tk.TclError:
                pass
            self._debounce_job = None

    def _schedule_debounced_save(self) -> None:
        self._cancel_debounce()
        self._debounce_job = self.after(self._debounce_ms, self.save_now)

    def _update_word_count(self, content: str) -> None:
        count = len(WORD_PATTERN.findall(content))
        self.word_count_var.set(f"{count} {'word' if count == 1 else 'words'}")

    def apply_syntax_highlighting(self) -> None:
        """Apply lightweight Markdown, YAML frontmatter, [[WikiLink]], and #tag highlighting."""
        for tag_name in ("frontmatter", "h1", "h2", "h3", "wikilink", "tag", "code"):
            self.text.tag_remove(tag_name, "1.0", tk.END)

        content = self.get_content()
        lines = content.splitlines()
        if not lines:
            return

        # 1. Detect leading YAML frontmatter
        fm_end_idx = -1
        if lines[0].lstrip("\ufeff").strip() == "---":
            for i in range(1, len(lines)):
                if lines[i].strip() in ("---", "..."):
                    fm_end_idx = i
                    break
        if fm_end_idx > 0:
            self.text.tag_add("frontmatter", "1.0", f"{fm_end_idx + 1}.end")

        in_code_block = False
        for idx, line in enumerate(lines):
            line_no = idx + 1
            if idx <= fm_end_idx:
                continue

            stripped = line.strip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                self.text.tag_add("code", f"{line_no}.0", f"{line_no}.end")
                in_code_block = not in_code_block
                continue

            if in_code_block:
                self.text.tag_add("code", f"{line_no}.0", f"{line_no}.end")
                continue

            # Headings
            h_match = _HEADING_RE.match(line)
            if h_match:
                level = len(h_match.group(1))
                self.text.tag_add(f"h{level}", f"{line_no}.0", f"{line_no}.end")

            # Inline code
            for m in _INLINE_CODE_RE.finditer(line):
                self.text.tag_add("code", f"{line_no}.{m.start()}", f"{line_no}.{m.end()}")

            # [[WikiLinks]]
            for m in WIKILINK_PATTERN.finditer(line):
                self.text.tag_add("wikilink", f"{line_no}.{m.start()}", f"{line_no}.{m.end()}")

            # Inline #tags
            for m in INLINE_TAG_PATTERN.finditer(line):
                hash_start = m.start(1) - 1
                self.text.tag_add("tag", f"{line_no}.{hash_start}", f"{line_no}.{m.end(1)}")

    def _on_key_press(self, event: tk.Event[tk.Misc]) -> str | None:
        if self._popup is not None and self._popup_listbox is not None:
            if event.keysym == "Down":
                self._move_popup_selection(1)
                return "break"
            if event.keysym == "Up":
                self._move_popup_selection(-1)
                return "break"
            if event.keysym in ("Return", "Tab"):
                self._accept_autocomplete()
                return "break"
            if event.keysym == "Escape":
                self._hide_autocomplete()
                return "break"
        return None

    def _on_key_release(self, event: tk.Event[tk.Misc]) -> None:
        if self._is_loading:
            return
        if event.keysym in ("Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Escape"):
            return

        content = self.get_content()
        self._update_word_count(content)
        self.apply_syntax_highlighting()

        if self._current_note is not None:
            self._dirty = True
            self._schedule_debounced_save()

        self._check_wikilink_autocomplete()

    def _check_wikilink_autocomplete(self) -> None:
        """Show floating completion list when cursor is inside an unclosed [[... prefix."""
        cursor = self.text.index(tk.INSERT)
        line_no, col_str = cursor.split(".")
        col = int(col_str)
        line_prefix = self.text.get(f"{line_no}.0", cursor)

        open_idx = line_prefix.rfind("[[")
        close_idx = line_prefix.rfind("]]")
        if open_idx == -1 or close_idx > open_idx:
            self._hide_autocomplete()
            return

        typed_prefix = line_prefix[open_idx + 2 :]
        if "|" in typed_prefix or "#" in typed_prefix:
            self._hide_autocomplete()
            return

        prefix_lower = typed_prefix.lower()
        candidates = [
            t for t in self._vault_titles if not prefix_lower or prefix_lower in t.lower()
        ][:12]
        if not candidates:
            self._hide_autocomplete()
            return

        self._show_autocomplete(candidates)

    def _show_autocomplete(self, candidates: list[str]) -> None:
        self._popup_candidates = candidates
        self.text.see(tk.INSERT)
        bbox = self.text.bbox(tk.INSERT)
        if bbox:
            bx, by, _bw, bh = bbox
        else:
            bx, by, _bw, bh = 16, 28, 0, 18
        screen_x = self.text.winfo_rootx() + bx
        screen_y = self.text.winfo_rooty() + by + bh + 4

        if self._popup is None or not self._popup.winfo_exists():
            self._popup = tk.Toplevel(self)
            self._popup.overrideredirect(True)
            self._popup.configure(bg=COLORS["border"])
            self._popup_listbox = tk.Listbox(
                self._popup,
                bg=COLORS["bg_elevated"],
                fg=COLORS["text_primary"],
                selectbackground=COLORS["bg_selected"],
                selectforeground=COLORS["accent_cyan"],
                font=FONTS["ui"],
                relief=tk.FLAT,
                borderwidth=0,
                activestyle="none",
                width=30,
                height=min(8, len(candidates)),
            )
            self._popup_listbox.pack(padx=1, pady=1)
            self._popup_listbox.bind("<Double-Button-1>", lambda _e: self._accept_autocomplete())
            self._popup_listbox.bind("<ButtonRelease-1>", lambda _e: self._accept_autocomplete())

        assert self._popup_listbox is not None
        self._popup_listbox.configure(height=min(8, len(candidates)))
        self._popup_listbox.delete(0, tk.END)
        for title in candidates:
            self._popup_listbox.insert(tk.END, f" {title}")
        self._popup_listbox.selection_set(0)
        self._popup.geometry(f"+{screen_x}+{screen_y}")
        self._popup.lift()

    def _move_popup_selection(self, delta: int) -> None:
        if self._popup_listbox is None:
            return
        size = self._popup_listbox.size()
        if size == 0:
            return
        sel = self._popup_listbox.curselection()
        idx = 0 if not sel else max(0, min(size - 1, sel[0] + delta))
        self._popup_listbox.selection_clear(0, tk.END)
        self._popup_listbox.selection_set(idx)
        self._popup_listbox.see(idx)

    def _accept_autocomplete(self) -> None:
        if self._popup_listbox is None or not self._popup_candidates:
            self._hide_autocomplete()
            return
        sel = self._popup_listbox.curselection()
        idx = sel[0] if sel else 0
        chosen_title = self._popup_candidates[idx]

        cursor = self.text.index(tk.INSERT)
        line_no = cursor.split(".")[0]
        line_prefix = self.text.get(f"{line_no}.0", cursor)
        open_idx = line_prefix.rfind("[[")
        if open_idx != -1:
            replace_start = f"{line_no}.{open_idx}"
            # Avoid duplicating closing brackets if already immediately after cursor
            next_two = self.text.get(cursor, f"{cursor}+2c")
            replace_end = f"{cursor}+2c" if next_two == "]]" else cursor
            self.text.delete(replace_start, replace_end)
            self.text.insert(replace_start, f"[[{chosen_title}]]")

        self._hide_autocomplete()
        self.apply_syntax_highlighting()
        self._dirty = True
        self._schedule_debounced_save()
        self.text.focus_set()

    def _hide_autocomplete(self) -> None:
        if self._popup is not None:
            try:
                self._popup.destroy()
            except tk.TclError:
                pass
        self._popup = None
        self._popup_listbox = None
        self._popup_candidates = []

    def _on_ctrl_click(self, event: tk.Event[tk.Misc]) -> str | None:
        """Navigate to a [[WikiLink]] target when the user Ctrl+Clicks it."""
        click_index = self.text.index(f"@{event.x},{event.y}")
        line_no, col_str = click_index.split(".")
        col = int(col_str)
        line_text = self.text.get(f"{line_no}.0", f"{line_no}.end")

        for match in WIKILINK_PATTERN.finditer(line_text):
            if match.start() <= col <= match.end():
                target_title = match.group(1).strip()
                if target_title:
                    self._on_navigate_wikilink(target_title)
                    return "break"
        return None
