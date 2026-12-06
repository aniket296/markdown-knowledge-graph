"""High-scale 500-note synthetic vault stress & performance benchmark tests."""

from __future__ import annotations

import math
from pathlib import Path
import random
import time

from src.core.force_layout import compute_force_layout
from src.core.graph_engine import build_vault_graph
from src.core.search_engine import fuzzy_search_titles, search_vault
from src.core.vault_indexer import index_vault


def _generate_500_note_vault(vault_dir: Path) -> None:
    """Create 500 notes with ~2,000 WikiLinks, 50 tags, 20 orphans, and 15 ghost links."""
    rng = random.Random(2026)
    folders = ["architecture", "research", "engineering", "pkm", "notes"]
    for folder in folders:
        (vault_dir / folder).mkdir(parents=True, exist_ok=True)

    tags_pool = [f"topic_{i:02d}" for i in range(50)]
    ghost_pool = [f"Ghost Concept {i:02d}" for i in range(15)]

    # 480 connected notes + 20 isolated orphans (indices 480..499)
    for idx in range(500):
        title = f"Knowledge Note {idx:03d}"
        folder = folders[idx % len(folders)]
        note_tags = rng.sample(tags_pool, k=2)

        links: list[str] = []
        if idx < 480:
            # ~4 outgoing links per connected note -> ~1,920+ links
            targets = rng.sample(range(480), k=4)
            for t in targets:
                if t != idx:
                    links.append(f"[[Knowledge Note {t:03d}]]")
            if idx < 60:
                links.append(f"[[{ghost_pool[idx % len(ghost_pool)]}]]")

        content = (
            "---\n"
            f'title: "{title}"\n'
            f"tags: [{note_tags[0]}, {note_tags[1]}]\n"
            "---\n\n"
            f"# {title}\n\n"
            f"Synthetic stress note #{idx} discussing distributed systems and knowledge graphs.\n"
            + ("References: " + ", ".join(links) + "\n" if links else "Standalone orphan note.\n")
        )
        (vault_dir / folder / f"{title}.md").write_text(content, encoding="utf-8")


def test_500_note_vault_stress_and_performance(tmp_path: Path) -> None:
    vault_dir = tmp_path / "stress_vault"
    vault_dir.mkdir()
    _generate_500_note_vault(vault_dir)

    # 1. Vault indexing (< 3.0s)
    t0 = time.perf_counter()
    notes = index_vault(str(vault_dir))
    index_elapsed = time.perf_counter() - t0
    assert len(notes) == 500
    assert index_elapsed < 3.0, f"index_vault took {index_elapsed:.2f}s (limit 3.0s)"

    # 2. Graph construction (< 1.0s)
    t1 = time.perf_counter()
    graph = build_vault_graph(notes)
    graph_elapsed = time.perf_counter() - t1
    assert graph.stats.total_notes == 500
    assert graph.stats.ghost_count == 15
    assert graph.stats.orphan_count == 20
    assert graph.stats.total_links >= 1800
    assert graph_elapsed < 1.0, f"build_vault_graph took {graph_elapsed:.2f}s (limit 1.0s)"

    # 3. Force-directed layout stability on 515 nodes
    compute_force_layout(graph, width=1200.0, height=900.0, iterations=40, seed=42)
    for node in graph.nodes.values():
        assert math.isfinite(node.x) and math.isfinite(node.y)
        assert 0.0 <= node.x <= 1200.0
        assert 0.0 <= node.y <= 900.0

    # 4. Fuzzy & full-text + #tag search (< 0.5s)
    t2 = time.perf_counter()
    fz = fuzzy_search_titles("Knowledge Note 250", notes, limit=20)
    sv = search_vault("#topic_05 distributed systems", notes)
    search_elapsed = time.perf_counter() - t2

    assert fz and fz[0].note_id == "knowledge note 250"
    assert len(sv) > 0
    assert search_elapsed < 0.5, f"search took {search_elapsed:.2f}s (limit 0.5s)"
