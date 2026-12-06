"""Knowledge graph builder, backlinks, unlinked mentions, and local subgraph extraction."""

from __future__ import annotations

from collections import deque
import re

from src.core.vault_indexer import FENCE_PATTERN, INLINE_CODE_PATTERN, WIKILINK_PATTERN
from src.models.graph_model import GraphEdge, GraphNode, VaultGraph, VaultStats
from src.models.note_model import BacklinkMatch, NoteDocument, UnlinkedMention


def build_lookup_table(notes: dict[str, NoteDocument]) -> dict[str, str]:
    """Map normalized note IDs, titles, and aliases to canonical note_id keys."""
    lookup: dict[str, str] = {}
    # Primary pass: canonical note_ids and titles take precedence
    for note_id, doc in notes.items():
        lookup[note_id.strip().lower()] = note_id
        lookup[doc.title.strip().lower()] = note_id

    # Secondary pass: aliases fill in any non-colliding keys
    for note_id, doc in notes.items():
        for alias in doc.aliases:
            key = alias.strip().lower()
            if key and key not in lookup:
                lookup[key] = note_id
    return lookup


def _compute_stats(nodes: dict[str, GraphNode], edges: list[GraphEdge]) -> VaultStats:
    """Compute VaultStats from a set of GraphNodes and GraphEdges."""
    real_nodes = [n for n in nodes.values() if not n.is_ghost]
    ghost_count = sum(1 for n in nodes.values() if n.is_ghost)
    orphan_count = sum(1 for n in real_nodes if n.total_degree == 0)

    hub_title = ""
    hub_degree = 0
    for node in real_nodes:
        if node.total_degree > hub_degree:
            hub_degree = node.total_degree
            hub_title = node.label

    return VaultStats(
        total_notes=len(real_nodes),
        total_links=len(edges),
        ghost_count=ghost_count,
        orphan_count=orphan_count,
        hub_note_title=hub_title,
        hub_degree=hub_degree,
    )


def build_vault_graph(notes: dict[str, NoteDocument]) -> VaultGraph:
    """Construct the full VaultGraph including real notes, ghost nodes, edges, and stats."""
    lookup = build_lookup_table(notes)
    nodes: dict[str, GraphNode] = {}

    for note_id, doc in notes.items():
        nodes[note_id] = GraphNode(
            node_id=note_id,
            label=doc.title,
            is_ghost=False,
            folder=doc.folder,
            tags=list(doc.tags),
        )

    edges: list[GraphEdge] = []
    seen_edges: set[tuple[str, str]] = set()

    for source_id, doc in notes.items():
        for link in doc.outgoing_links:
            raw_target = link.target_title.strip()
            if not raw_target:
                continue

            normalized_target = raw_target.lower()
            resolved_id = lookup.get(normalized_target)

            if resolved_id is not None:
                target_id = resolved_id
                is_ghost_edge = False
            else:
                target_id = normalized_target
                is_ghost_edge = True
                if target_id not in nodes:
                    nodes[target_id] = GraphNode(
                        node_id=target_id,
                        label=raw_target,
                        is_ghost=True,
                        folder="",
                        tags=[],
                    )

            if target_id == source_id:
                continue

            edge_key = (source_id, target_id)
            if edge_key in seen_edges:
                continue
            seen_edges.add(edge_key)

            edges.append(
                GraphEdge(
                    source_id=source_id,
                    target_id=target_id,
                    is_ghost_edge=is_ghost_edge,
                )
            )
            nodes[source_id].out_degree += 1
            nodes[target_id].in_degree += 1

    stats = _compute_stats(nodes, edges)
    return VaultGraph(nodes=nodes, edges=edges, stats=stats)


def _extract_line_snippet(raw_content: str, line_number: int, max_len: int = 140) -> str:
    """Return a trimmed single-line context snippet for a 1-based line number."""
    lines = raw_content.splitlines()
    if 1 <= line_number <= len(lines):
        snippet = lines[line_number - 1].strip()
        if len(snippet) > max_len:
            return snippet[: max_len - 3].rstrip() + "..."
        return snippet
    return ""


def get_backlinks(target_note_id: str, notes: dict[str, NoteDocument]) -> list[BacklinkMatch]:
    """Return all explicit incoming [[WikiLink]] references pointing to target_note_id."""
    normalized_target = target_note_id.strip().lower()
    lookup = build_lookup_table(notes)
    canonical_target = lookup.get(normalized_target, normalized_target)

    matches: list[BacklinkMatch] = []
    for source_id, doc in notes.items():
        if source_id == canonical_target:
            continue
        for link in doc.outgoing_links:
            link_key = link.target_title.strip().lower()
            resolved = lookup.get(link_key, link_key)
            if resolved == canonical_target:
                snippet = _extract_line_snippet(doc.raw_content, link.line_number)
                matches.append(
                    BacklinkMatch(
                        source_note_id=source_id,
                        source_title=doc.title,
                        line_number=link.line_number,
                        context_snippet=snippet,
                    )
                )

    matches.sort(key=lambda m: (m.source_title.lower(), m.line_number))
    return matches


def _find_frontmatter_end_line(lines: list[str]) -> int:
    """Return the 1-based line number of the first body line after YAML frontmatter."""
    if not lines or lines[0].lstrip("\ufeff").strip() != "---":
        return 1
    for idx in range(1, len(lines)):
        if lines[idx].strip() in ("---", "..."):
            return idx + 2
    return 1


def _mask_excluded_spans(line: str) -> str:
    """Replace [[WikiLinks]] and inline code spans with spaces of equal length."""
    chars = list(line)
    for pattern in (WIKILINK_PATTERN, INLINE_CODE_PATTERN):
        for match in pattern.finditer(line):
            for idx in range(match.start(), match.end()):
                chars[idx] = " "
    return "".join(chars)


def get_unlinked_mentions(
    target_note: NoteDocument,
    notes: dict[str, NoteDocument],
) -> list[UnlinkedMention]:
    """Find plain-text mentions of target_note's title or aliases not wrapped in [[...]]."""
    candidate_terms: list[str] = []
    if len(target_note.title.strip()) >= 3:
        candidate_terms.append(target_note.title.strip())
    for alias in target_note.aliases:
        cleaned = alias.strip()
        if len(cleaned) >= 3 and cleaned.lower() != target_note.title.strip().lower():
            candidate_terms.append(cleaned)

    if not candidate_terms:
        return []

    # Match longer terms first so multi-word titles take precedence over shorter aliases
    candidate_terms.sort(key=len, reverse=True)
    escaped_terms = [re.escape(term) for term in candidate_terms]
    mention_regex = re.compile(r"(?<!\w)(" + "|".join(escaped_terms) + r")(?!\w)", re.IGNORECASE)

    mentions: list[UnlinkedMention] = []

    for source_id, doc in notes.items():
        if source_id == target_note.note_id:
            continue

        lines = doc.raw_content.splitlines()
        body_start_line = _find_frontmatter_end_line(lines)

        in_fenced_code = False
        fence_marker = ""

        for idx, line in enumerate(lines):
            line_number = idx + 1
            if line_number < body_start_line:
                continue

            fence_match = FENCE_PATTERN.match(line)
            if fence_match:
                marker = fence_match.group(1)
                if not in_fenced_code:
                    in_fenced_code = True
                    fence_marker = marker
                elif marker == fence_marker:
                    in_fenced_code = False
                    fence_marker = ""
                continue

            if in_fenced_code:
                continue

            masked = _mask_excluded_spans(line)
            match = mention_regex.search(masked)
            if match:
                matched_text = line[match.start() : match.end()]
                snippet = _extract_line_snippet(doc.raw_content, line_number)
                mentions.append(
                    UnlinkedMention(
                        source_note_id=source_id,
                        source_title=doc.title,
                        line_number=line_number,
                        matched_term=matched_text,
                        context_snippet=snippet,
                    )
                )

    mentions.sort(key=lambda m: (m.source_title.lower(), m.line_number))
    return mentions


def link_unlinked_mention(
    source_note: NoteDocument,
    mention: UnlinkedMention,
    target_title: str | None = None,
) -> str:
    """Convert a plain-text mention on mention.line_number into a [[WikiLink]]."""
    lines = source_note.raw_content.splitlines(keepends=True)
    line_idx = mention.line_number - 1
    if line_idx < 0 or line_idx >= len(lines):
        return source_note.raw_content

    original_line = lines[line_idx]
    line_ending = ""
    if original_line.endswith("\r\n"):
        line_ending = "\r\n"
        line_body = original_line[:-2]
    elif original_line.endswith("\n"):
        line_ending = "\n"
        line_body = original_line[:-1]
    else:
        line_body = original_line

    masked = _mask_excluded_spans(line_body)
    term_regex = re.compile(
        r"(?<!\w)" + re.escape(mention.matched_term) + r"(?!\w)",
        re.IGNORECASE,
    )
    match = term_regex.search(masked)
    if not match:
        return source_note.raw_content

    canonical_target = (target_title or mention.matched_term).strip()
    matched_slice = line_body[match.start() : match.end()]
    if canonical_target.lower() == matched_slice.lower():
        replacement = f"[[{canonical_target}]]"
    else:
        replacement = f"[[{canonical_target}|{matched_slice}]]"

    updated_line = line_body[: match.start()] + replacement + line_body[match.end() :] + line_ending
    lines[line_idx] = updated_line
    return "".join(lines)


def extract_local_subgraph(
    vault_graph: VaultGraph,
    center_node_id: str,
    depth: int = 1,
) -> VaultGraph:
    """Extract a focused 1-hop or 2-hop undirected neighborhood around center_node_id."""
    normalized_center = center_node_id.strip().lower()
    if normalized_center not in vault_graph.nodes:
        return VaultGraph(
            nodes={},
            edges=[],
            stats=VaultStats(0, 0, 0, 0, "", 0),
        )

    max_depth = max(0, depth)

    # Build undirected adjacency list
    adjacency: dict[str, set[str]] = {nid: set() for nid in vault_graph.nodes}
    for edge in vault_graph.edges:
        if edge.source_id in adjacency and edge.target_id in adjacency:
            adjacency[edge.source_id].add(edge.target_id)
            adjacency[edge.target_id].add(edge.source_id)

    visited: set[str] = {normalized_center}
    queue: deque[tuple[str, int]] = deque([(normalized_center, 0)])

    while queue:
        current, dist = queue.popleft()
        if dist >= max_depth:
            continue
        for neighbor in adjacency.get(current, ()):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, dist + 1))

    sub_nodes: dict[str, GraphNode] = {}
    for nid in visited:
        orig = vault_graph.nodes[nid]
        sub_nodes[nid] = GraphNode(
            node_id=orig.node_id,
            label=orig.label,
            is_ghost=orig.is_ghost,
            folder=orig.folder,
            tags=list(orig.tags),
            in_degree=0,
            out_degree=0,
            x=orig.x,
            y=orig.y,
        )

    sub_edges: list[GraphEdge] = []
    for edge in vault_graph.edges:
        if edge.source_id in sub_nodes and edge.target_id in sub_nodes:
            sub_edges.append(
                GraphEdge(
                    source_id=edge.source_id,
                    target_id=edge.target_id,
                    is_ghost_edge=edge.is_ghost_edge,
                )
            )
            sub_nodes[edge.source_id].out_degree += 1
            sub_nodes[edge.target_id].in_degree += 1

    stats = _compute_stats(sub_nodes, sub_edges)
    return VaultGraph(nodes=sub_nodes, edges=sub_edges, stats=stats)
