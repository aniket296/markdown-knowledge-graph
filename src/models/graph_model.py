"""Strongly-typed domain models for the knowledge graph and vault statistics."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class GraphNode:
    """Represents a note (or unresolved ghost target) in the knowledge graph."""

    node_id: str
    label: str
    is_ghost: bool = False
    folder: str = ""
    tags: list[str] = field(default_factory=list)
    in_degree: int = 0
    out_degree: int = 0
    x: float = 0.0
    y: float = 0.0

    @property
    def total_degree(self) -> int:
        """Return total number of incoming and outgoing connections."""
        return self.in_degree + self.out_degree


@dataclass
class GraphEdge:
    """Represents a directed link between two graph nodes."""

    source_id: str
    target_id: str
    is_ghost_edge: bool = False


@dataclass
class VaultStats:
    """Aggregate health and connectivity statistics for a Markdown vault."""

    total_notes: int
    total_links: int
    ghost_count: int
    orphan_count: int
    hub_note_title: str = ""
    hub_degree: int = 0


@dataclass
class VaultGraph:
    """Complete graph representation of a vault with nodes, edges, and stats."""

    nodes: dict[str, GraphNode]
    edges: list[GraphEdge]
    stats: VaultStats
