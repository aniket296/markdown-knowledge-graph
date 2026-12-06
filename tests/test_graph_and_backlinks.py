"""Unit tests for src/core/graph_engine.py (graph, backlinks, unlinked mentions, subgraphs)."""

from __future__ import annotations

from src.core.graph_engine import (
    build_vault_graph,
    extract_local_subgraph,
    get_backlinks,
    get_unlinked_mentions,
    link_unlinked_mention,
)
from src.models.graph_model import VaultGraph
from src.models.note_model import NoteDocument


def test_build_vault_graph_nodes_ghosts_orphans_and_stats(sample_notes: dict[str, NoteDocument]) -> None:
    graph = build_vault_graph(sample_notes)

    assert graph.stats.total_notes == 5
    assert graph.stats.ghost_count == 1
    assert graph.stats.orphan_count == 1
    assert "ghost target" in graph.nodes
    assert graph.nodes["ghost target"].is_ghost is True
    assert graph.nodes["orphan note"].total_degree == 0
    assert graph.stats.hub_degree > 0
    assert graph.stats.hub_note_title != ""
    assert any(e.is_ghost_edge and e.target_id == "ghost target" for e in graph.edges)


def test_get_backlinks_resolves_titles_and_aliases(sample_notes: dict[str, NoteDocument]) -> None:
    # Alpha Note is linked by Index (direct), Beta Note (via alias AlphaConcept), and Gamma Note (direct)
    alpha_backlinks = get_backlinks("alpha note", sample_notes)
    sources = {b.source_note_id for b in alpha_backlinks}
    assert sources == {"index", "beta note", "gamma note"}
    assert all(b.context_snippet for b in alpha_backlinks)

    # Index is linked by Alpha Note via alias "Home Page"
    index_backlinks = get_backlinks("index", sample_notes)
    assert len(index_backlinks) == 1
    assert index_backlinks[0].source_note_id == "alpha note"


def test_unlinked_mentions_and_one_click_linking(sample_notes: dict[str, NoteDocument]) -> None:
    beta_note = sample_notes["beta note"]
    mentions = get_unlinked_mentions(beta_note, sample_notes)

    # Alpha Note contains plain-text "Beta Note", while Index already wraps [[Beta Note#Deep Dive]]
    assert len(mentions) == 1
    mention = mentions[0]
    assert mention.source_note_id == "alpha note"
    assert mention.matched_term == "Beta Note"

    updated_md = link_unlinked_mention(sample_notes["alpha note"], mention, target_title=beta_note.title)
    assert "[[Beta Note]]" in updated_md
    assert "Plain mention of [[Beta Note]] without brackets." in updated_md


def test_extract_local_subgraph_one_hop_vs_two_hop(sample_graph: VaultGraph) -> None:
    sub_1 = extract_local_subgraph(sample_graph, "index", depth=1)
    assert "index" in sub_1.nodes
    assert "alpha note" in sub_1.nodes
    assert "beta note" in sub_1.nodes
    assert "ghost target" in sub_1.nodes
    # Gamma Note is 2 hops away from Index (Index -> Alpha Note -> Gamma Note)
    assert "gamma note" not in sub_1.nodes
    assert "orphan note" not in sub_1.nodes

    sub_2 = extract_local_subgraph(sample_graph, "index", depth=2)
    assert "gamma note" in sub_2.nodes
    assert "orphan note" not in sub_2.nodes
