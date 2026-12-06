"""Comprehensive backend edge-case tests for indexer, graph engine, force layout, and search."""

from __future__ import annotations

import math
from pathlib import Path

from src.core.force_layout import compute_force_layout
from src.core.graph_engine import (
    build_vault_graph,
    extract_local_subgraph,
    get_backlinks,
    get_unlinked_mentions,
    link_unlinked_mention,
)
from src.core.search_engine import fuzzy_search_titles, search_vault
from src.core.vault_indexer import index_vault, parse_note_file
from src.models.graph_model import GraphEdge, GraphNode, VaultGraph, VaultStats


# ---------------------------------------------------------------------------
# 1.1 Vault Indexer & Parser Edge Cases
# ---------------------------------------------------------------------------


def test_malformed_and_exotic_yaml_frontmatter(tmp_path: Path) -> None:
    # 1. Unclosed frontmatter
    unclosed = tmp_path / "Unclosed.md"
    unclosed.write_text("---\ntitle: Unclosed\ntags: [a, b]\n# Still body [[Home]]\n", encoding="utf-8")
    doc_unclosed = parse_note_file(str(unclosed), str(tmp_path))
    assert doc_unclosed.title == "Unclosed"
    assert any(l.target_title == "Home" for l in doc_unclosed.outgoing_links)

    # 2. Invalid YAML syntax
    invalid = tmp_path / "InvalidYaml.md"
    invalid.write_text("---\ntitle: : [broken\n---\nBody with #oktag and [[ValidLink]]\n", encoding="utf-8")
    doc_invalid = parse_note_file(str(invalid), str(tmp_path))
    assert doc_invalid.title == "InvalidYaml"
    assert "oktag" in doc_invalid.tags
    assert [l.target_title for l in doc_invalid.outgoing_links] == ["ValidLink"]

    # 3. Tags as single string, None, and empty frontmatter
    single_tag = tmp_path / "SingleTag.md"
    single_tag.write_text("---\ntitle: Single\ntags: '#Alpha, Beta'\n---\nHello\n", encoding="utf-8")
    doc_single = parse_note_file(str(single_tag), str(tmp_path))
    assert doc_single.tags == ["alpha", "beta"]

    none_tag = tmp_path / "NoneTag.md"
    none_tag.write_text("---\ntitle: NoneTag\ntags:\naliases:\n---\nBody\n", encoding="utf-8")
    doc_none = parse_note_file(str(none_tag), str(tmp_path))
    assert doc_none.tags == []
    assert doc_none.aliases == []

    empty_fm = tmp_path / "EmptyFM.md"
    empty_fm.write_text("---\n---\nJust text #solo\n", encoding="utf-8")
    doc_empty_fm = parse_note_file(str(empty_fm), str(tmp_path))
    assert doc_empty_fm.title == "EmptyFM"
    assert doc_empty_fm.tags == ["solo"]

    # 4. Unicode & emoji titles and tags
    uni = tmp_path / "Café 🚀.md"
    uni.write_text(
        "---\n"
        'title: "Café 🚀 Architecture"\n'
        "tags: [résumé, 🚀launch]\n"
        'aliases: ["日本語ノート"]\n'
        "---\n\n"
        "Body referencing [[日本語ノート]] and #design\n",
        encoding="utf-8",
    )
    doc_uni = parse_note_file(str(uni), str(tmp_path))
    assert doc_uni.title == "Café 🚀 Architecture"
    assert "résumé" in doc_uni.tags
    assert "🚀launch" in doc_uni.tags
    assert "design" in doc_uni.tags
    assert doc_uni.aliases == ["日本語ノート"]


def test_complex_wikilink_syntax_and_code_exclusion(tmp_path: Path) -> None:
    note = tmp_path / "ComplexLinks.md"
    note.write_text(
        "---\n"
        'title: "Complex Links"\n'
        "---\n\n"
        "Line with [[Simple Note]], [[Target|Custom Alias]], [[Target#Heading]], and [[Target#Heading|Display]].\n"
        "| Col1 | Col2 |\n"
        "| --- | --- |\n"
        "| [[Table Link]] | [[Table Target|TblAlias]] |\n\n"
        "> Blockquote referencing [[Quoted Note#Sec 1]] and #quoted_tag\n\n"
        "Inline code `[[InlineFake]] and #inline_fake` must be ignored.\n\n"
        "```markdown\n"
        "[[FencedFake]]\n"
        "#fenced_fake\n"
        "```\n"
        "~~~\n"
        "[[TildeFake]] #tilde_fake\n"
        "~~~\n",
        encoding="utf-8",
    )

    doc = parse_note_file(str(note), str(tmp_path))
    targets = [(l.target_title, l.heading_anchor, l.display_text) for l in doc.outgoing_links]

    assert ("Simple Note", "", "Simple Note") in targets
    assert ("Target", "", "Custom Alias") in targets
    assert ("Target", "Heading", "Target") in targets
    assert ("Target", "Heading", "Display") in targets
    assert ("Table Link", "", "Table Link") in targets
    assert ("Table Target", "", "TblAlias") in targets
    assert ("Quoted Note", "Sec 1", "Quoted Note") in targets

    raw_targets = {l.target_title for l in doc.outgoing_links}
    assert "InlineFake" not in raw_targets
    assert "FencedFake" not in raw_targets
    assert "TildeFake" not in raw_targets

    assert "quoted_tag" in doc.tags
    assert "inline_fake" not in doc.tags
    assert "fenced_fake" not in doc.tags
    assert "tilde_fake" not in doc.tags


def test_filesystem_edge_cases(tmp_path: Path) -> None:
    # 1. Empty vault directory
    empty_vault = tmp_path / "empty_vault"
    empty_vault.mkdir()
    assert index_vault(str(empty_vault)) == {}
    assert index_vault(str(tmp_path / "nonexistent_dir")) == {}

    # 2. Deeply nested (5 levels), duplicate filenames in different folders, hidden dirs, empty & non-UTF8 files
    vault = tmp_path / "hostile_vault"
    deep = vault / "a" / "b" / "c" / "d" / "e"
    deep.mkdir(parents=True)
    (vault / "folder1").mkdir()
    (vault / "folder2").mkdir()
    for hidden in (".git", ".obsidian", ".venv"):
        (vault / hidden).mkdir()
        (vault / hidden / "secret.md").write_text("# Secret\n", encoding="utf-8")

    (deep / "DeepNote.md").write_text("# Deep Note\n", encoding="utf-8")
    (vault / "folder1" / "Shared.md").write_text("# Shared One\n", encoding="utf-8")
    (vault / "folder2" / "Shared.md").write_text("# Shared Two\n", encoding="utf-8")
    (vault / "Empty.md").write_text("", encoding="utf-8")
    # Invalid UTF-8 bytes
    (vault / "BinaryJunk.md").write_bytes(b"\xff\xfe\x80\x81 # Raw [[DeepNote]]\n")

    notes = index_vault(str(vault))
    assert len(notes) == 5
    assert "secret" not in notes
    assert notes["deepnote"].folder == "a/b/c/d/e"
    assert "empty" in notes and notes["empty"].word_count == 0
    assert "binaryjunk" in notes
    assert any(l.target_title == "DeepNote" for l in notes["binaryjunk"].outgoing_links)


# ---------------------------------------------------------------------------
# 1.2 Graph Engine & Associative Intelligence Edge Cases
# ---------------------------------------------------------------------------


def test_self_loops_and_bidirectional_cycles(tmp_path: Path) -> None:
    (tmp_path / "A.md").write_text("# A\nSelf [[A]] and [[B]]\n", encoding="utf-8")
    (tmp_path / "B.md").write_text("# B\nBack [[A]] and forward [[C]]\n", encoding="utf-8")
    (tmp_path / "C.md").write_text("# C\nCycle [[A]]\n", encoding="utf-8")

    notes = index_vault(str(tmp_path))
    graph = build_vault_graph(notes)

    # Self-loop A -> A should be ignored; edges are A->B, B->A, B->C, C->A (4 edges)
    assert len(graph.edges) == 4
    assert graph.nodes["a"].out_degree == 1
    assert graph.nodes["a"].in_degree == 2
    assert graph.nodes["b"].out_degree == 2
    assert graph.nodes["b"].in_degree == 1

    # BFS local subgraph must terminate cleanly on cycles
    sub1 = extract_local_subgraph(graph, "a", depth=1)
    assert set(sub1.nodes.keys()) == {"a", "b", "c"}
    sub2 = extract_local_subgraph(graph, "a", depth=2)
    assert set(sub2.nodes.keys()) == {"a", "b", "c"}


def test_ghost_nodes_shared_degree_and_alias_resolution(tmp_path: Path) -> None:
    (tmp_path / "Target.md").write_text(
        "---\ntitle: Target Note\naliases: [TgtAlias]\n---\n# Target Note\n",
        encoding="utf-8",
    )
    (tmp_path / "Source1.md").write_text("Link [[TgtAlias]] and [[Missing Idea]]\n", encoding="utf-8")
    (tmp_path / "Source2.md").write_text("Also links [[missing idea]]\n", encoding="utf-8")

    notes = index_vault(str(tmp_path))
    graph = build_vault_graph(notes)

    # Alias resolves to real node, NOT a ghost node
    assert "tgtalias" not in graph.nodes
    assert graph.nodes["target note"].is_ghost is False
    assert graph.nodes["target note"].in_degree == 1

    # Single shared Ghost Node with in_degree == 2
    assert graph.stats.ghost_count == 1
    ghost = graph.nodes["missing idea"]
    assert ghost.is_ghost is True
    assert ghost.in_degree == 2

    bl = get_backlinks("target note", notes)
    assert len(bl) == 1 and bl[0].source_note_id == "source1"


def test_unlinked_mentions_whole_word_exclusion_and_exact_linking(tmp_path: Path) -> None:
    (tmp_path / "Graph.md").write_text("---\ntitle: Graph\n---\n# Graph\n", encoding="utf-8")
    (tmp_path / "Essay.md").write_text(
        "---\n"
        'title: "Essay on Graph"\n'
        "tags: [graph]\n"
        "---\n\n"
        "Paragraph about Graphing algorithms.\n"
        "Already linked [[Graph]] here.\n"
        "This sentence discusses graph theory in plain text.\n",
        encoding="utf-8",
    )

    notes = index_vault(str(tmp_path))
    mentions = get_unlinked_mentions(notes["graph"], notes)

    # Must NOT match YAML frontmatter, "Paragraph", "Graphing", or "[[Graph]]"
    assert len(mentions) == 1
    assert mentions[0].line_number == 8
    assert mentions[0].matched_term.lower() == "graph"

    updated = link_unlinked_mention(notes["essay on graph"], mentions[0], target_title="Graph")
    lines = updated.splitlines()
    # Frontmatter untouched
    assert lines[1] == 'title: "Essay on Graph"'
    # Non-matching lines untouched
    assert lines[5] == "Paragraph about Graphing algorithms."
    assert lines[6] == "Already linked [[Graph]] here."
    # Exact line wrapped
    assert lines[7] == "This sentence discusses [[Graph]] theory in plain text."


def test_orphan_and_hub_stats_across_topologies(tmp_path: Path) -> None:
    # Empty vault
    empty_g = build_vault_graph({})
    assert empty_g.stats == VaultStats(0, 0, 0, 0, "", 0)

    # Single-note vault
    (tmp_path / "Solo.md").write_text("# Solo\n", encoding="utf-8")
    single_g = build_vault_graph(index_vault(str(tmp_path)))
    assert single_g.stats.total_notes == 1
    assert single_g.stats.orphan_count == 1
    assert single_g.stats.hub_degree == 0

    # Disconnected clusters
    (tmp_path / "C1A.md").write_text("[[C1B]]\n", encoding="utf-8")
    (tmp_path / "C1B.md").write_text("[[C1A]]\n", encoding="utf-8")
    (tmp_path / "C2A.md").write_text("[[C2B]] [[C2C]]\n", encoding="utf-8")
    (tmp_path / "C2B.md").write_text("[[C2A]]\n", encoding="utf-8")
    (tmp_path / "C2C.md").write_text("[[C2A]]\n", encoding="utf-8")
    cluster_g = build_vault_graph(index_vault(str(tmp_path)))
    assert cluster_g.stats.total_notes == 6
    assert cluster_g.stats.orphan_count == 1
    assert cluster_g.stats.hub_note_title == "C2A"
    assert cluster_g.stats.hub_degree == 4


# ---------------------------------------------------------------------------
# 1.3 Force-Directed Layout & Search Engine Edge Cases
# ---------------------------------------------------------------------------


def test_force_layout_stability_across_topologies() -> None:
    w, h = 800.0, 600.0

    # 0 nodes, 1 node, 2 disconnected nodes
    for count in (0, 1, 2):
        nodes = {f"n{i}": GraphNode(f"n{i}", f"N{i}") for i in range(count)}
        g = VaultGraph(nodes=nodes, edges=[], stats=VaultStats(count, 0, 0, count))
        compute_force_layout(g, width=w, height=h, iterations=60, seed=7)
        for node in g.nodes.values():
            assert math.isfinite(node.x) and math.isfinite(node.y)
            assert 0.0 <= node.x <= w and 0.0 <= node.y <= h

    # Star graph: 1 hub + 30 spokes
    star_nodes = {"hub": GraphNode("hub", "Hub", out_degree=30)}
    star_edges = []
    for i in range(30):
        nid = f"spoke_{i}"
        star_nodes[nid] = GraphNode(nid, f"Spoke {i}", in_degree=1)
        star_edges.append(GraphEdge("hub", nid))
    star_g = VaultGraph(star_nodes, star_edges, VaultStats(31, 30, 0, 0, "Hub", 30))
    compute_force_layout(star_g, width=w, height=h, iterations=120, seed=42)
    for node in star_g.nodes.values():
        assert math.isfinite(node.x) and math.isfinite(node.y)
        assert 0.0 <= node.x <= w and 0.0 <= node.y <= h

    # Complete cluster K15
    k_nodes = {f"k{i}": GraphNode(f"k{i}", f"K{i}", in_degree=14, out_degree=14) for i in range(15)}
    k_edges = [GraphEdge(f"k{i}", f"k{j}") for i in range(15) for j in range(15) if i != j]
    k_g = VaultGraph(k_nodes, k_edges, VaultStats(15, len(k_edges), 0, 0, "K0", 28))
    compute_force_layout(k_g, width=w, height=h, iterations=100, seed=99)
    for node in k_g.nodes.values():
        assert math.isfinite(node.x) and math.isfinite(node.y)
        assert 0.0 <= node.x <= w and 0.0 <= node.y <= h


def test_search_ranking_and_regex_special_characters(tmp_path: Path) -> None:
    (tmp_path / "Python.md").write_text("---\ntitle: Python\ntags: [code]\n---\nGuide to C++ and (a|b) [test]\n", encoding="utf-8")
    (tmp_path / "My Python Guide.md").write_text("---\ntitle: My Python Guide\ntags: [code]\n---\nBody\n", encoding="utf-8")
    (tmp_path / "P_y_t_h_o_n_Fuzzy.md").write_text("---\ntitle: P_y_t_h_o_n_Fuzzy\ntags: [misc]\n---\nBody\n", encoding="utf-8")

    notes = index_vault(str(tmp_path))

    # Exact/prefix > substring > fuzzy subsequence
    ranked = fuzzy_search_titles("python", notes)
    assert [r.note_id for r in ranked[:3]] == ["python", "my python guide", "p_y_t_h_o_n_fuzzy"]

    # Special regex metacharacters must never raise re.error
    for hostile_query in ("C++", "[test]", "(a|b)", ".*+?", "\\", "$^"):
        fz = fuzzy_search_titles(hostile_query, notes)
        assert isinstance(fz, list)
        sv = search_vault(hostile_query, notes)
        assert isinstance(sv, list)

    # Combined #tag + special character text query
    cpp_hits = search_vault("#code C++", notes)
    assert len(cpp_hits) == 1
    assert cpp_hits[0].note_id == "python"


def test_file_ops_and_config_edge_cases(tmp_path: Path, monkeypatch) -> None:
    from src.utils.config import get_graph_physics_iterations, get_index_debounce_ms
    from src.utils.file_ops import (
        create_note_file,
        create_or_open_daily_note,
        read_markdown_file,
        sanitize_filename,
    )

    # Filename sanitization on Windows-illegal characters and blank titles
    assert sanitize_filename('Bad<>:"/\\|?*Name') == "Bad Name"
    assert sanitize_filename("   ...   ") == "Untitled Note"

    # Duplicate note creation does not overwrite existing note
    p1 = create_note_file(str(tmp_path), "Duplicate Title", initial_body="First")
    p2 = create_note_file(str(tmp_path), "Duplicate Title", initial_body="Second")
    assert p1 != p2
    assert "First" in read_markdown_file(p1)
    assert "Second" in read_markdown_file(p2)

    # Daily note creation is idempotent (second call returns same path without overwriting)
    d1 = create_or_open_daily_note(str(tmp_path), "Daily")
    Path(d1).write_text("# Custom Daily Content\n", encoding="utf-8")
    d2 = create_or_open_daily_note(str(tmp_path), "Daily")
    assert d1 == d2
    assert read_markdown_file(d2) == "# Custom Daily Content\n"

    # Invalid env integers fall back safely to defaults
    monkeypatch.setenv("GRAPH_PHYSICS_ITERATIONS", "not_a_number")
    monkeypatch.setenv("INDEX_DEBOUNCE_MS", "-50")
    assert get_graph_physics_iterations() == 120
    assert get_index_debounce_ms() == 50

