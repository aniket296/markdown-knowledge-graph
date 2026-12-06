"""Strongly-typed domain models for Markdown notes, WikiLinks, and backlinks."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class WikiLink:
    """Represents a parsed [[WikiLink]] reference inside a Markdown note."""

    raw_text: str
    target_title: str
    display_text: str
    heading_anchor: str = ""
    line_number: int = 1


@dataclass
class BacklinkMatch:
    """Represents an explicit incoming [[WikiLink]] from another note."""

    source_note_id: str
    source_title: str
    line_number: int
    context_snippet: str


@dataclass
class UnlinkedMention:
    """Represents a plain-text mention of a note's title or alias in another note."""

    source_note_id: str
    source_title: str
    line_number: int
    matched_term: str
    context_snippet: str


@dataclass
class NoteDocument:
    """Represents a single indexed Markdown note in a local vault."""

    note_id: str
    title: str
    file_path: str
    relative_path: str
    folder: str
    raw_content: str
    body_content: str
    tags: list[str] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    outgoing_links: list[WikiLink] = field(default_factory=list)
    word_count: int = 0
    modified_ts: float = 0.0
