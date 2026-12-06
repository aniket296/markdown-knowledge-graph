"""Interactive Pan/Zoom/Drag Force-Directed Graph Visualizer on native tk.Canvas."""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import ttk
from typing import Callable

from src.gui.styles import COLORS, FONTS, folder_color
from src.models.graph_model import GraphNode, VaultGraph


class GraphCanvas(ttk.Frame):
    """Interactive graph visualizer supporting zoom, pan, node dragging, click-to-open, and hover tooltips."""

    MIN_ZOOM = 0.25
    MAX_ZOOM = 4.0

    def __init__(
        self,
        parent: tk.Misc,
        on_select_note: Callable[[str], None],
        on_create_ghost: Callable[[str], None],
    ) -> None:
        super().__init__(parent, style="Canvas.TFrame")
        self._on_select_note = on_select_note
        self._on_create_ghost = on_create_ghost

        self._graph: VaultGraph | None = None
        self._active_note_id: str | None = None
        self._highlighted_ids: set[str] = set()
        self._hovered_node_id: str | None = None

        # Viewport transform: screen = world * zoom + offset
        self._zoom: float = 1.0
        self._offset_x: float = 0.0
        self._offset_y: float = 0.0

        # Pointer interaction state
        self._drag_mode: str | None = None  # "node" or "pan"
        self._drag_node_id: str | None = None
        self._drag_start_sx: float = 0.0
        self._drag_start_sy: float = 0.0
        self._last_sx: float = 0.0
        self._last_sy: float = 0.0
        self._drag_moved: bool = False

        # Header strip
        header = ttk.Frame(self, style="Card.TFrame", padding=(10, 5))
        header.pack(side=tk.TOP, fill=tk.X)
        self.header_var = tk.StringVar(value="Knowledge Graph  •  Drag nodes, scroll to zoom, drag canvas to pan")
        ttk.Label(header, textvariable=self.header_var, style="CardMuted.TLabel").pack(side=tk.LEFT)

        self.canvas = tk.Canvas(
            self,
            bg=COLORS["bg_canvas"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.canvas.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)
        self.canvas.bind("<MouseWheel>", self._on_mouse_wheel)
        self.canvas.bind("<Button-4>", self._on_mouse_wheel)
        self.canvas.bind("<Button-5>", self._on_mouse_wheel)
        self.canvas.bind("<Configure>", lambda _e: self.redraw())

    def world_to_screen(self, wx: float, wy: float) -> tuple[float, float]:
        """Transform world coordinates to canvas screen coordinates."""
        return (wx * self._zoom + self._offset_x, wy * self._zoom + self._offset_y)

    def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        """Transform canvas screen coordinates to world coordinates."""
        return ((sx - self._offset_x) / self._zoom, (sy - self._offset_y) / self._zoom)

    def _node_radius_world(self, node: GraphNode) -> float:
        """Compute node radius in world units scaled smoothly by total_degree."""
        base = 7.5 if node.is_ghost else 9.0
        return min(22.0, base + math.sqrt(max(0, node.total_degree)) * 3.1)

    def hit_test_node(self, sx: float, sy: float) -> str | None:
        """Return the topmost node_id under canvas coordinates (sx, sy), or None."""
        if self._graph is None:
            return None
        best_id: str | None = None
        best_dist = float("inf")
        for node_id, node in self._graph.nodes.items():
            nx, ny = self.world_to_screen(node.x, node.y)
            r = max(8.0, self._node_radius_world(node) * self._zoom) + 3.0
            dist = math.hypot(sx - nx, sy - ny)
            if dist <= r and dist < best_dist:
                best_dist = dist
                best_id = node_id
        return best_id

    def set_graph(
        self,
        graph: VaultGraph,
        active_note_id: str | None = None,
        highlighted_ids: set[str] | None = None,
        fit_view: bool = True,
    ) -> None:
        """Load a new VaultGraph into the visualizer and render it."""
        self._graph = graph
        if active_note_id is not None:
            self._active_note_id = active_note_id
        if highlighted_ids is not None:
            self._highlighted_ids = set(highlighted_ids)
        if fit_view:
            self.reset_view(redraw=False)
        self.redraw()

    def set_active_note(self, note_id: str | None) -> None:
        """Highlight the active note with a glowing cyan ring."""
        self._active_note_id = note_id
        self.redraw()

    def set_highlighted_nodes(self, node_ids: set[str]) -> None:
        """Highlight search/tag matching nodes in bright amber."""
        self._highlighted_ids = set(node_ids)
        self.redraw()

    def reset_view(self, redraw: bool = True) -> None:
        """Fit all graph nodes neatly inside the visible canvas viewport."""
        raw_w = self.canvas.winfo_width()
        raw_h = self.canvas.winfo_height()
        cw = raw_w if raw_w > 10 else 640
        ch = raw_h if raw_h > 10 else 480

        if self._graph is None or not self._graph.nodes:
            self._zoom = 1.0
            self._offset_x = 0.0
            self._offset_y = 0.0
            if redraw:
                self.redraw()
            return

        xs = [n.x for n in self._graph.nodes.values()]
        ys = [n.y for n in self._graph.nodes.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)

        span_x = max(80.0, max_x - min_x)
        span_y = max(80.0, max_y - min_y)
        pad = min(64.0, cw * 0.12, ch * 0.12)
        zoom_x = max(self.MIN_ZOOM, (cw - 2 * pad) / span_x)
        zoom_y = max(self.MIN_ZOOM, (ch - 2 * pad) / span_y)
        self._zoom = max(self.MIN_ZOOM, min(1.5, min(zoom_x, zoom_y)))

        center_wx = (min_x + max_x) * 0.5
        center_wy = (min_y + max_y) * 0.5
        self._offset_x = cw * 0.5 - center_wx * self._zoom
        self._offset_y = ch * 0.5 - center_wy * self._zoom

        if redraw:
            self.redraw()

    def redraw(self) -> None:
        """Render edges, nodes, labels, and hover tooltip onto the canvas."""
        self.canvas.delete("all")
        if self._graph is None or not self._graph.nodes:
            cw = max(200, self.canvas.winfo_width())
            ch = max(150, self.canvas.winfo_height())
            self.canvas.create_text(
                cw * 0.5,
                ch * 0.5,
                text="Open a Markdown vault to visualize your knowledge graph",
                fill=COLORS["text_muted"],
                font=FONTS["ui"],
            )
            return

        # 1. Draw edges
        for edge in self._graph.edges:
            src = self._graph.nodes.get(edge.source_id)
            dst = self._graph.nodes.get(edge.target_id)
            if src is None or dst is None:
                continue
            x1, y1 = self.world_to_screen(src.x, src.y)
            x2, y2 = self.world_to_screen(dst.x, dst.y)

            touches_active = (
                self._active_note_id is not None
                and (edge.source_id == self._active_note_id or edge.target_id == self._active_note_id)
            )

            if edge.is_ghost_edge:
                color = COLORS["accent_amber"] if touches_active else COLORS["edge_ghost"]
                self.canvas.create_line(x1, y1, x2, y2, fill=color, width=1.4, dash=(4, 4))
            else:
                color = COLORS["edge_active"] if touches_active else COLORS["edge_solid"]
                width = 2.0 if touches_active else 1.2
                self.canvas.create_line(x1, y1, x2, y2, fill=color, width=width)

        # 2. Draw nodes & labels
        for node_id, node in self._graph.nodes.items():
            sx, sy = self.world_to_screen(node.x, node.y)
            r = max(5.5, self._node_radius_world(node) * self._zoom)

            is_active = node_id == self._active_note_id
            is_highlighted = node_id in self._highlighted_ids
            is_hovered = node_id == self._hovered_node_id

            if is_active:
                # Glowing cyan outer ring
                ring_r = r + 5.0
                self.canvas.create_oval(
                    sx - ring_r,
                    sy - ring_r,
                    sx + ring_r,
                    sy + ring_r,
                    outline=COLORS["accent_cyan"],
                    width=2.5,
                )

            if is_highlighted:
                hl_r = r + 3.5
                self.canvas.create_oval(
                    sx - hl_r,
                    sy - hl_r,
                    sx + hl_r,
                    sy + hl_r,
                    outline=COLORS["accent_amber"],
                    width=2.2,
                )

            if node.is_ghost:
                self.canvas.create_oval(
                    sx - r,
                    sy - r,
                    sx + r,
                    sy + r,
                    fill=COLORS["bg_surface"],
                    outline=COLORS["accent_amber"] if (is_hovered or is_highlighted) else COLORS["text_muted"],
                    width=1.8,
                    dash=(3, 3),
                )
            else:
                fill_color = COLORS["accent_amber"] if is_highlighted else folder_color(node.folder)
                outline_color = COLORS["text_primary"] if (is_active or is_hovered) else COLORS["bg_canvas"]
                self.canvas.create_oval(
                    sx - r,
                    sy - r,
                    sx + r,
                    sy + r,
                    fill=fill_color,
                    outline=outline_color,
                    width=2.0 if (is_active or is_hovered) else 1.4,
                )

            # Label below node
            if self._zoom >= 0.45 or is_active or is_hovered or is_highlighted:
                label_color = (
                    COLORS["accent_cyan"]
                    if is_active
                    else (COLORS["accent_amber"] if is_highlighted else (COLORS["text_muted"] if node.is_ghost else COLORS["text_secondary"]))
                )
                label_text = node.label if len(node.label) <= 28 else node.label[:25] + "..."
                self.canvas.create_text(
                    sx,
                    sy + r + 11,
                    text=label_text,
                    fill=label_color,
                    font=FONTS["ui_bold"] if is_active else FONTS["ui_small"],
                )

        # 3. Hover tooltip card
        if self._hovered_node_id and self._hovered_node_id in self._graph.nodes:
            self._draw_tooltip(self._graph.nodes[self._hovered_node_id])

    def _draw_tooltip(self, node: GraphNode) -> None:
        sx, sy = self.world_to_screen(node.x, node.y)
        r = max(6.0, self._node_radius_world(node) * self._zoom)

        subtitle = "Ghost Node (Click to create)" if node.is_ghost else (node.folder or "Vault Root")
        lines = [
            node.label,
            f"{subtitle}  •  In: {node.in_degree} | Out: {node.out_degree}",
        ]
        tip_text = "\n".join(lines)

        tx = min(max(12.0, sx + r + 12), max(12.0, self.canvas.winfo_width() - 230))
        ty = max(12.0, sy - r - 38)

        text_id = self.canvas.create_text(
            tx + 8,
            ty + 6,
            text=tip_text,
            anchor=tk.NW,
            fill=COLORS["text_primary"],
            font=FONTS["ui_small"],
        )
        bbox = self.canvas.bbox(text_id)
        if bbox:
            pad_x, pad_y = 8, 5
            rect_id = self.canvas.create_rectangle(
                bbox[0] - pad_x,
                bbox[1] - pad_y,
                bbox[2] + pad_x,
                bbox[3] + pad_y,
                fill=COLORS["bg_elevated"],
                outline=COLORS["accent_cyan"] if not node.is_ghost else COLORS["accent_amber"],
                width=1,
            )
            self.canvas.tag_lower(rect_id, text_id)

    def _on_press(self, event: tk.Event[tk.Misc]) -> None:
        self._drag_start_sx = float(event.x)
        self._drag_start_sy = float(event.y)
        self._last_sx = float(event.x)
        self._last_sy = float(event.y)
        self._drag_moved = False

        hit = self.hit_test_node(event.x, event.y)
        if hit is not None:
            self._drag_mode = "node"
            self._drag_node_id = hit
        else:
            self._drag_mode = "pan"
            self._drag_node_id = None
            self.canvas.configure(cursor="fleur")

    def _on_drag(self, event: tk.Event[tk.Misc]) -> None:
        if self._drag_mode is None:
            return
        sx, sy = float(event.x), float(event.y)
        if math.hypot(sx - self._drag_start_sx, sy - self._drag_start_sy) > 4.0:
            self._drag_moved = True

        dx = sx - self._last_sx
        dy = sy - self._last_sy
        self._last_sx = sx
        self._last_sy = sy

        if self._drag_mode == "node" and self._drag_node_id and self._graph:
            node = self._graph.nodes.get(self._drag_node_id)
            if node is not None:
                wx, wy = self.screen_to_world(sx, sy)
                node.x = wx
                node.y = wy
                self.redraw()
        elif self._drag_mode == "pan":
            self._offset_x += dx
            self._offset_y += dy
            self.redraw()

    def _on_release(self, event: tk.Event[tk.Misc]) -> None:
        self.canvas.configure(cursor="hand2")
        was_node_click = (
            self._drag_mode == "node"
            and self._drag_node_id is not None
            and not self._drag_moved
        )
        clicked_id = self._drag_node_id
        self._drag_mode = None
        self._drag_node_id = None

        if was_node_click and clicked_id and self._graph and clicked_id in self._graph.nodes:
            node = self._graph.nodes[clicked_id]
            if node.is_ghost:
                self._on_create_ghost(node.label)
            else:
                self._on_select_note(node.node_id)

    def _on_motion(self, event: tk.Event[tk.Misc]) -> None:
        if self._drag_mode is not None:
            return
        hit = self.hit_test_node(event.x, event.y)
        if hit != self._hovered_node_id:
            self._hovered_node_id = hit
            self.canvas.configure(cursor="hand2" if hit else "arrow")
            self.redraw()

    def _on_leave(self, _event: tk.Event[tk.Misc]) -> None:
        if self._hovered_node_id is not None:
            self._hovered_node_id = None
            self.redraw()

    def _on_mouse_wheel(self, event: tk.Event[tk.Misc]) -> None:
        if getattr(event, "num", None) == 4 or getattr(event, "delta", 0) > 0:
            factor = 1.12
        else:
            factor = 1.0 / 1.12

        new_zoom = max(self.MIN_ZOOM, min(self.MAX_ZOOM, self._zoom * factor))
        if abs(new_zoom - self._zoom) < 1e-6:
            return

        # Keep world point under cursor stationary while zooming
        wx, wy = self.screen_to_world(float(event.x), float(event.y))
        self._zoom = new_zoom
        self._offset_x = float(event.x) - wx * self._zoom
        self._offset_y = float(event.y) - wy * self._zoom
        self.redraw()
