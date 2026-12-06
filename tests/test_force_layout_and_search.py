"""Unit tests for src/core/force_layout.py and src/core/search_engine.py."""

from __future__ import annotations

import math

from src.core.force_layout import compute_force_layout
from src.core.graph_engine import build_vault_graph
from src.core.search_engine import fuzzy_search_titles, search_vault
from src.models.graph_model import GraphNode, VaultGraph, VaultStats
from src.models.note_model import NoteDocument


def test_force_layout_produces_deterministic_bounded_coordinates(sample_notes: dict[str, NoteDocument]) -> None:
    g1 = compute_force_layout(build_vault_graph(sample_notes), width=800.0, height=600.0, iterations=120, seed=42)
    g2 = compute_force_layout(build_vault_graph(sample_notes), width=800.0, height=600.0, iterations=120, seed=42)

    assert len(g1.nodes) == 6
    coords = set()
    for nid, node in g1.nodes.items():
        assert math.isfinite(node.x) and math.isfinite(node.y)
        assert 0.0 <= node.x <= 800.0
        assert 0.0 <= node.y <= 600.0
        # Deterministic across runs with identical seed
        assert node.x == g2.nodes[nid].x
        assert node.y == g2.nodes[nid].y
        coords.add((node.x, node.y))

    # All nodes occupy distinct positions
    assert len(coords) == len(g1.nodes)


def test_force_layout_handles_empty_and_single_node_graphs() -> None:
    empty = VaultGraph(nodes={}, edges=[], stats=VaultStats(0, 0, 0, 0))
    compute_force_layout(empty, width=600.0, height=400.0)
    assert empty.nodes == {}

    single_node = GraphNode(node_id="solo", label="Solo")
    single = VaultGraph(nodes={"solo": single_node}, edges=[], stats=VaultStats(1, 0, 0, 1))
    compute_force_layout(single, width=600.0, height=400.0)
    assert single.nodes["solo"].x == 300.0
    assert single.nodes["solo"].y == 200.0


def test_fuzzy_search_titles_ranking_and_alias_matching(sample_notes: dict[str, NoteDocument]) -> None:
    # Exact/prefix match ranks first
    res_prefix = fuzzy_search_titles("alp", sample_notes)
    assert res_prefix
    assert res_prefix[0].note_id == "alpha note"

    # Alias match finds Index via "Home Page"
    res_alias = fuzzy_search_titles("Home Page", sample_notes)
    assert res_alias
    assert res_alias[0].note_id == "index"

    # Subsequence fuzzy match ("gmn" -> Gamma Note)
    res_fuzzy = fuzzy_search_titles("gmn", sample_notes)
    assert any(r.note_id == "gamma note" for r in res_fuzzy)


def test_search_vault_full_text_and_tag_filtering(sample_notes: dict[str, NoteDocument]) -> None:
    # Inline #tag filter
    concept_hits = search_vault("#concept", sample_notes)
    assert {r.note_id for r in concept_hits} == {"alpha note", "beta note"}

    # Explicit tag_filter + text query
    eng_hits = search_vault("alias", sample_notes, tag_filter="engineering")
    assert len(eng_hits) == 1
    assert eng_hits[0].note_id == "beta note"
    assert "alias" in eng_hits[0].match_snippet.lower()

    # Body-only text match
    isolated_hits = search_vault("isolated note", sample_notes)
    assert len(isolated_hits) == 1
    assert isolated_hits[0].note_id == "orphan note"
