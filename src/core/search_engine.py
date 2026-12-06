"""Fuzzy title switcher and full-text + #tag search engine for Markdown vaults."""

from __future__ import annotations

from dataclasses import dataclass, field
from difflib import SequenceMatcher
import re
from typing import Optional

from src.models.note_model import NoteDocument

_QUERY_TAG_TOKEN = re.compile(r"#([A-Za-z][A-Za-z0-9_/-]*)")


@dataclass
class SearchResult:
    """Ranked search match returned by fuzzy_search_titles or search_vault."""

    note_id: str
    title: str
    score: float
    match_snippet: str = ""
    tags: list[str] = field(default_factory=list)


def _subsequence_score(query_lower: str, target_lower: str) -> float:
    """Return a [0.0, 1.0] score if all characters of query_lower appear in order."""
    if not query_lower or not target_lower:
        return 0.0
    q_idx = 0
    first_pos = -1
    last_pos = -1
    for t_idx, ch in enumerate(target_lower):
        if ch == query_lower[q_idx]:
            if first_pos == -1:
                first_pos = t_idx
            last_pos = t_idx
            q_idx += 1
            if q_idx == len(query_lower):
                break
    if q_idx < len(query_lower):
        return 0.0
    span = max(1, last_pos - first_pos + 1)
    compactness = len(query_lower) / span
    return 0.45 + 0.35 * compactness


def _score_title_candidate(query_lower: str, candidate: str) -> float:
    """Score a single title or alias string against a normalized lowercase query."""
    cand_lower = candidate.strip().lower()
    if not cand_lower:
        return 0.0
    if cand_lower == query_lower:
        return 100.0
    if cand_lower.startswith(query_lower):
        return 90.0 - min(10.0, (len(cand_lower) - len(query_lower)) * 0.25)
    pos = cand_lower.find(query_lower)
    if pos != -1:
        # Word-boundary substring match scores higher than mid-word match
        boundary_bonus = 6.0 if pos == 0 or not cand_lower[pos - 1].isalnum() else 0.0
        return 70.0 + boundary_bonus - min(12.0, pos * 0.4)

    subseq = _subsequence_score(query_lower, cand_lower)
    ratio = SequenceMatcher(None, query_lower, cand_lower).ratio()
    if subseq > 0.0:
        return 35.0 + subseq * 25.0 + ratio * 10.0
    if ratio >= 0.45:
        return ratio * 45.0
    return 0.0


def fuzzy_search_titles(
    query: str,
    notes: dict[str, NoteDocument],
    limit: int = 20,
) -> list[SearchResult]:
    """Rank notes for the Ctrl+K Quick Switcher by prefix, substring, and fuzzy similarity."""
    cleaned = query.strip().lower()
    max_results = max(1, limit)

    if not cleaned:
        ordered = sorted(notes.values(), key=lambda d: d.title.lower())
        return [
            SearchResult(
                note_id=doc.note_id,
                title=doc.title,
                score=1.0,
                match_snippet=doc.folder or "Root",
                tags=list(doc.tags),
            )
            for doc in ordered[:max_results]
        ]

    results: list[SearchResult] = []
    for doc in notes.values():
        best_score = _score_title_candidate(cleaned, doc.title)
        matched_alias = ""
        for alias in doc.aliases:
            alias_score = _score_title_candidate(cleaned, alias) * 0.92
            if alias_score > best_score:
                best_score = alias_score
                matched_alias = alias

        if best_score > 0.0:
            snippet = f"Alias: {matched_alias}" if matched_alias else (doc.folder or "Root")
            results.append(
                SearchResult(
                    note_id=doc.note_id,
                    title=doc.title,
                    score=round(best_score, 3),
                    match_snippet=snippet,
                    tags=list(doc.tags),
                )
            )

    results.sort(key=lambda r: (-r.score, r.title.lower()))
    return results[:max_results]


def _find_body_snippet(doc: NoteDocument, text_query: str, max_len: int = 120) -> str:
    """Return the first body line matching text_query as a trimmed snippet."""
    query_lower = text_query.lower()
    for line in doc.body_content.splitlines():
        stripped = line.strip()
        if stripped and query_lower in stripped.lower():
            if len(stripped) > max_len:
                return stripped[: max_len - 3].rstrip() + "..."
            return stripped
    return doc.folder or "Root"


def search_vault(
    query: str,
    notes: dict[str, NoteDocument],
    tag_filter: Optional[str] = None,
) -> list[SearchResult]:
    """Search vault notes with optional #tag filtering and full-text title/body matching."""
    required_tags: set[str] = set()
    if tag_filter:
        normalized_filter = tag_filter.strip().lstrip("#").lower()
        if normalized_filter:
            required_tags.add(normalized_filter)

    # Extract any inline #tag tokens from the query string
    for match in _QUERY_TAG_TOKEN.finditer(query):
        required_tags.add(match.group(1).strip().lower())

    text_query = _QUERY_TAG_TOKEN.sub(" ", query).strip()
    text_query_lower = text_query.lower()

    results: list[SearchResult] = []
    for doc in notes.values():
        doc_tag_set = {t.lower() for t in doc.tags}
        if required_tags and not required_tags.issubset(doc_tag_set):
            continue

        if not text_query_lower:
            # Tag-only or empty search
            tag_preview = " ".join(f"#{t}" for t in doc.tags[:4]) if doc.tags else (doc.folder or "Root")
            results.append(
                SearchResult(
                    note_id=doc.note_id,
                    title=doc.title,
                    score=50.0,
                    match_snippet=tag_preview,
                    tags=list(doc.tags),
                )
            )
            continue

        title_score = _score_title_candidate(text_query_lower, doc.title)
        body_lower = doc.body_content.lower()
        body_occurrences = body_lower.count(text_query_lower)

        # Also check partial tag match if user typed a tag name without '#'
        tag_hit = any(text_query_lower in t for t in doc_tag_set)

        total_score = 0.0
        snippet = ""
        if title_score >= 45.0:
            total_score += title_score
            snippet = doc.folder or "Root"
        if body_occurrences > 0:
            total_score += 40.0 + min(25.0, body_occurrences * 5.0)
            snippet = _find_body_snippet(doc, text_query)
        elif tag_hit and total_score == 0.0:
            total_score += 35.0
            snippet = " ".join(f"#{t}" for t in doc.tags[:5])

        if total_score > 0.0:
            results.append(
                SearchResult(
                    note_id=doc.note_id,
                    title=doc.title,
                    score=round(total_score, 3),
                    match_snippet=snippet,
                    tags=list(doc.tags),
                )
            )

    results.sort(key=lambda r: (-r.score, r.title.lower()))
    return results
