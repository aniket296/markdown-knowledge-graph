"""Programmatically generate the multi-resolution Windows .ico asset."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw


BG_INDIGO = (30, 27, 75, 255)        # #1E1B4B
BG_DEEP = (15, 23, 42, 255)          # #0F172A
BORDER_INDIGO = (99, 102, 241, 255)  # #6366F1
EDGE_CYAN = (6, 182, 212, 210)       # #06B6D4
EDGE_MUTED = (129, 140, 248, 180)    # #818CF8
NODE_CYAN = (6, 182, 212, 255)       # #06B6D4
NODE_LIGHT = (165, 243, 252, 255)    # #A5F3FC
NODE_INDIGO = (129, 140, 248, 255)   # #818CF8
NODE_AMBER = (245, 158, 11, 255)     # #F59E0B


def render_constellation_icon(size: int = 512) -> Image.Image:
    """Render a crisp Midnight-Indigo & Cyan node-link constellation badge."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = int(size * 0.06)
    radius = int(size * 0.22)
    outer_box = [pad, pad, size - pad, size - pad]

    # Rounded badge background
    draw.rounded_rectangle(outer_box, radius=radius, fill=BG_INDIGO, outline=BORDER_INDIGO, width=max(2, size // 32))

    # Subtle inner recessed circle glow
    inner_pad = int(size * 0.14)
    draw.ellipse(
        [inner_pad, inner_pad, size - inner_pad, size - inner_pad],
        fill=BG_DEEP,
        outline=(49, 46, 129, 180),
        width=max(1, size // 64),
    )

    # Constellation node coordinates (normalized 0..1)
    nodes = [
        (0.50, 0.48, 0.105, NODE_CYAN, NODE_LIGHT),    # 0: Central hub
        (0.27, 0.30, 0.068, NODE_INDIGO, NODE_LIGHT),  # 1: Top-left
        (0.74, 0.28, 0.062, NODE_CYAN, NODE_LIGHT),    # 2: Top-right
        (0.26, 0.70, 0.062, NODE_CYAN, NODE_LIGHT),    # 3: Bottom-left
        (0.75, 0.69, 0.072, NODE_INDIGO, NODE_LIGHT),  # 4: Bottom-right
        (0.50, 0.20, 0.048, NODE_AMBER, None),         # 5: Top accent
        (0.52, 0.80, 0.048, NODE_CYAN, None),          # 6: Bottom accent
    ]

    edges = [
        (0, 1, EDGE_CYAN),
        (0, 2, EDGE_CYAN),
        (0, 3, EDGE_CYAN),
        (0, 4, EDGE_CYAN),
        (0, 5, EDGE_MUTED),
        (0, 6, EDGE_MUTED),
        (1, 5, EDGE_MUTED),
        (2, 5, EDGE_MUTED),
        (1, 3, EDGE_MUTED),
        (2, 4, EDGE_MUTED),
        (3, 6, EDGE_MUTED),
        (4, 6, EDGE_MUTED),
    ]

    line_width = max(2, int(size * 0.022))
    for src_idx, dst_idx, color in edges:
        x1, y1 = int(nodes[src_idx][0] * size), int(nodes[src_idx][1] * size)
        x2, y2 = int(nodes[dst_idx][0] * size), int(nodes[dst_idx][1] * size)
        draw.line([(x1, y1), (x2, y2)], fill=color, width=line_width)

    for nx, ny, nr, fill_color, core_color in nodes:
        cx, cy = int(nx * size), int(ny * size)
        r = max(2, int(nr * size))
        # Outer dark halo for crisp separation over edges
        halo = max(1, int(size * 0.015))
        draw.ellipse([cx - r - halo, cy - r - halo, cx + r + halo, cy + r + halo], fill=BG_DEEP)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill_color)
        if core_color is not None and r >= 5:
            cr = max(2, int(r * 0.42))
            draw.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=core_color)

    return img


def generate_icon(output_path: Path | None = None) -> Path:
    """Generate and save a multi-resolution ICO file."""
    project_root = Path(__file__).resolve().parent.parent
    target = output_path or (project_root / "assets" / "app_icon.ico")
    target.parent.mkdir(parents=True, exist_ok=True)

    base_img = render_constellation_icon(512)
    sizes = [(16, 16), (32, 32), (48, 48), (256, 256)]
    base_img.save(target, format="ICO", sizes=sizes)
    return target


if __name__ == "__main__":
    saved_path = generate_icon()
    print(f"Generated icon at: {saved_path} ({saved_path.stat().st_size} bytes)")
