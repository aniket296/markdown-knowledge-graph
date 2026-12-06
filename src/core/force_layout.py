"""Pure-Python Fruchterman-Reingold force-directed graph layout solver."""

from __future__ import annotations

import math
import random

from src.models.graph_model import VaultGraph


def compute_force_layout(
    graph: VaultGraph,
    width: float = 800.0,
    height: float = 600.0,
    iterations: int = 120,
    seed: int = 42,
) -> VaultGraph:
    """Compute deterministic 2D coordinates for all nodes in graph using Fruchterman-Reingold."""
    node_ids = sorted(graph.nodes.keys())
    n = len(node_ids)
    if n == 0:
        return graph

    usable_w = max(200.0, float(width))
    usable_h = max(200.0, float(height))
    padding = min(64.0, usable_w * 0.1, usable_h * 0.1)
    cx = usable_w * 0.5
    cy = usable_h * 0.5

    if n == 1:
        node = graph.nodes[node_ids[0]]
        node.x = cx
        node.y = cy
        return graph

    rng = random.Random(seed)
    init_radius = min(usable_w - 2.0 * padding, usable_h - 2.0 * padding) * 0.36

    pos_x: dict[str, float] = {}
    pos_y: dict[str, float] = {}
    for idx, nid in enumerate(node_ids):
        angle = (2.0 * math.pi * idx) / n
        jitter_r = init_radius * (0.85 + 0.30 * rng.random())
        pos_x[nid] = cx + math.cos(angle) * jitter_r + rng.uniform(-6.0, 6.0)
        pos_y[nid] = cy + math.sin(angle) * jitter_r + rng.uniform(-6.0, 6.0)

    inner_w = max(100.0, usable_w - 2.0 * padding)
    inner_h = max(100.0, usable_h - 2.0 * padding)
    area = inner_w * inner_h
    k = math.sqrt(area / max(1, n)) * 0.85
    k_sq = k * k

    # Filter valid edges once
    valid_edges = [
        (e.source_id, e.target_id)
        for e in graph.edges
        if e.source_id in pos_x and e.target_id in pos_x and e.source_id != e.target_id
    ]

    total_iters = max(1, int(iterations))
    initial_temp = min(inner_w, inner_h) * 0.18
    gravity_strength = 0.08

    for step in range(total_iters):
        disp_x: dict[str, float] = {nid: 0.0 for nid in node_ids}
        disp_y: dict[str, float] = {nid: 0.0 for nid in node_ids}

        # 1. Pairwise repulsive forces
        for i in range(n):
            u = node_ids[i]
            ux = pos_x[u]
            uy = pos_y[u]
            for j in range(i + 1, n):
                v = node_ids[j]
                dx = ux - pos_x[v]
                dy = uy - pos_y[v]
                dist_sq = dx * dx + dy * dy
                if dist_sq < 1e-4:
                    # Deterministic micro-separation if two nodes coincide
                    dx = rng.uniform(-1.0, 1.0) or 0.5
                    dy = rng.uniform(-1.0, 1.0) or 0.5
                    dist_sq = dx * dx + dy * dy
                dist = math.sqrt(dist_sq)
                force = k_sq / dist
                fx = (dx / dist) * force
                fy = (dy / dist) * force
                disp_x[u] += fx
                disp_y[u] += fy
                disp_x[v] -= fx
                disp_y[v] -= fy

        # 2. Attractive spring forces along edges
        for u, v in valid_edges:
            dx = pos_x[u] - pos_x[v]
            dy = pos_y[u] - pos_y[v]
            dist = math.hypot(dx, dy)
            if dist < 1e-4:
                continue
            force = (dist * dist) / k
            fx = (dx / dist) * force
            fy = (dy / dist) * force
            disp_x[u] -= fx
            disp_y[u] -= fy
            disp_x[v] += fx
            disp_y[v] += fy

        # 3. Gentle center gravity to keep orphan nodes neatly inside the viewport
        for nid in node_ids:
            gx = cx - pos_x[nid]
            gy = cy - pos_y[nid]
            disp_x[nid] += gx * gravity_strength
            disp_y[nid] += gy * gravity_strength

        # 4. Apply displacement clamped by linear cooling temperature
        temp = initial_temp * (1.0 - (step / total_iters))
        temp = max(1.0, temp)

        for nid in node_ids:
            dx = disp_x[nid]
            dy = disp_y[nid]
            disp_len = math.hypot(dx, dy)
            if disp_len > 1e-6:
                scale = min(disp_len, temp) / disp_len
                pos_x[nid] += dx * scale
                pos_y[nid] += dy * scale

            # Soft viewport clamping during simulation
            pos_x[nid] = min(usable_w - padding, max(padding, pos_x[nid]))
            pos_y[nid] = min(usable_h - padding, max(padding, pos_y[nid]))

    # Final normalization into [padding, width - padding] x [padding, height - padding]
    min_x = min(pos_x.values())
    max_x = max(pos_x.values())
    min_y = min(pos_y.values())
    max_y = max(pos_y.values())

    span_x = max_x - min_x
    span_y = max_y - min_y

    for nid in node_ids:
        if span_x > 1e-3:
            nx = padding + ((pos_x[nid] - min_x) / span_x) * inner_w
        else:
            nx = cx
        if span_y > 1e-3:
            ny = padding + ((pos_y[nid] - min_y) / span_y) * inner_h
        else:
            ny = cy

        node = graph.nodes[nid]
        node.x = round(min(usable_w - padding, max(padding, nx)), 3)
        node.y = round(min(usable_h - padding, max(padding, ny)), 3)

    return graph
