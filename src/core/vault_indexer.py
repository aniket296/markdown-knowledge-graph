"""Local Markdown vault indexer with YAML frontmatter, WikiLink, and inline tag parsing."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

from src.models.note_model import NoteDocument, WikiLink
from src.utils.file_ops import read_markdown_file

WIKILINK_PATTERN = re.compile(r"\[\[([^\]\|#]+)(?:#([^\]\|]+))?(?:\|([^\]]+))?\]\]")
INLINE_TAG_PATTERN = re.compile(r"(?:^|[\s(\[,;])#([A-Za-z][A-Za-z0-9_/-]*)")
FENCE_PATTERN = re.compile(r"^\s*(```|~~~)")
INLINE_CODE_PATTERN = re.compile(r"`[^`\n]+`")
WORD_PATTERN = re.compile(r"\b\w+\b")

SKIP_DIR_NAMES = {
    ".git",
    ".obsidian",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    ".trash",
}


def _extract_frontmatter(raw_content: str) -> tuple[dict[str, Any], str, int]:
    """Extract leading YAML frontmatter block if present.

    Returns:
        Tuple of (parsed_yaml_dict, body_content, body_start_line_1based).
    """
    lines = raw_content.splitlines(keepends=True)
    if not lines:
        return {}, "", 1

    first_line = lines[0].lstrip("\ufeff").strip()
    if first_line != "---":
        return {}, raw_content, 1

    closing_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() in ("---", "..."):
            closing_idx = idx
            break

    if closing_idx is None:
        return {}, raw_content, 1

    yaml_text = "".join(lines[1:closing_idx])
    body_content = "".join(lines[closing_idx + 1 :])
    body_start_line = closing_idx + 2  # 1-based line number of first body line

    try:
        parsed = yaml.safe_load(yaml_text)
        metadata = parsed if isinstance(parsed, dict) else {}
    except yaml.YAMLError:
        metadata = {}

    return metadata, body_content, body_start_line


def _normalize_string_list(value: Any, strip_hash: bool = False, lowercase: bool = False) -> list[str]:
    """Normalize a YAML scalar or list into a deduplicated list of strings."""
    raw_items: list[str] = []
    if isinstance(value, str):
        # Support comma-separated or single string values
        parts = [p.strip() for p in value.split(",")]
        raw_items.extend(p for p in parts if p)
    elif isinstance(value, (list, tuple, set)):
        for item in value:
            if item is not None:
                text = str(item).strip()
                if text:
                    raw_items.append(text)

    seen: set[str] = set()
    result: list[str] = []
    for item in raw_items:
        cleaned = item.lstrip("#").strip() if strip_hash else item.strip()
        if not cleaned:
            continue
        final_val = cleaned.lower() if lowercase else cleaned
        key = final_val.lower()
        if key not in seen:
            seen.add(key)
            result.append(final_val)
    return result


def _strip_wikilinks_and_code(line: str) -> str:
    """Remove inline code spans and [[WikiLinks]] so heading anchors aren't misparsed as #tags."""
    without_code = INLINE_CODE_PATTERN.sub(" ", line)
    return WIKILINK_PATTERN.sub(" ", without_code)


def _extract_links_and_inline_tags(
    body_content: str,
    body_start_line: int,
) -> tuple[list[WikiLink], list[str]]:
    """Scan body lines (skipping fenced code blocks) for [[WikiLinks]] and inline #tags."""
    links: list[WikiLink] = []
    inline_tags: list[str] = []
    seen_tags: set[str] = set()

    in_fenced_code = False
    fence_marker = ""

    for offset, line in enumerate(body_content.splitlines()):
        line_number = body_start_line + offset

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

        # Ignore inline code spans when scanning for links and tags
        line_no_code = INLINE_CODE_PATTERN.sub(" ", line)

        for match in WIKILINK_PATTERN.finditer(line_no_code):
            raw_text = match.group(0)
            target_title = match.group(1).strip()
            heading_anchor = (match.group(2) or "").strip()
            display_text = (match.group(3) or target_title).strip()
            if not target_title:
                continue
            links.append(
                WikiLink(
                    raw_text=raw_text,
                    target_title=target_title,
                    display_text=display_text,
                    heading_anchor=heading_anchor,
                    line_number=line_number,
                )
            )

        tag_scan_line = _strip_wikilinks_and_code(line)
        for tag_match in INLINE_TAG_PATTERN.finditer(tag_scan_line):
            tag = tag_match.group(1).strip().lower()
            if tag and tag not in seen_tags:
                seen_tags.add(tag)
                inline_tags.append(tag)

    return links, inline_tags


def parse_note_file(file_path: str, vault_root: str) -> NoteDocument:
    """Parse a single Markdown file into a strongly-typed NoteDocument."""
    path = Path(file_path).resolve()
    root = Path(vault_root).resolve()

    raw_content = read_markdown_file(str(path))
    metadata, body_content, body_start_line = _extract_frontmatter(raw_content)

    # Resolve title from YAML frontmatter or filename stem
    raw_title = metadata.get("title")
    if isinstance(raw_title, str) and raw_title.strip():
        title = raw_title.strip()
    else:
        title = path.stem.strip() or "Untitled"

    yaml_tags = _normalize_string_list(metadata.get("tags"), strip_hash=True, lowercase=True)
    aliases = _normalize_string_list(metadata.get("aliases"), strip_hash=False, lowercase=False)

    outgoing_links, inline_tags = _extract_links_and_inline_tags(body_content, body_start_line)

    # Merge YAML tags and inline tags while preserving order and uniqueness
    merged_tags: list[str] = []
    seen_tag_keys: set[str] = set()
    for tag in yaml_tags + inline_tags:
        key = tag.lower()
        if key not in seen_tag_keys:
            seen_tag_keys.add(key)
            merged_tags.append(key)

    try:
        rel = path.relative_to(root)
        relative_path = rel.as_posix()
        folder = "" if rel.parent == Path(".") else rel.parent.as_posix()
    except ValueError:
        relative_path = path.name
        folder = ""

    word_count = len(WORD_PATTERN.findall(body_content))
    try:
        modified_ts = path.stat().st_mtime
    except OSError:
        modified_ts = 0.0

    note_id = title.strip().lower()

    return NoteDocument(
        note_id=note_id,
        title=title,
        file_path=str(path),
        relative_path=relative_path,
        folder=folder,
        raw_content=raw_content,
        body_content=body_content,
        tags=merged_tags,
        aliases=aliases,
        outgoing_links=outgoing_links,
        word_count=word_count,
        modified_ts=modified_ts,
    )


def index_vault(vault_root: str) -> dict[str, NoteDocument]:
    """Recursively index all Markdown (.md) notes in a vault folder."""
    root = Path(vault_root).resolve()
    if not root.exists() or not root.is_dir():
        return {}

    notes: dict[str, NoteDocument] = {}
    md_files: list[Path] = []

    for dirpath, dirnames, filenames in os.walk(root):
        # Prune hidden and ignored directories in-place
        dirnames[:] = sorted(
            d for d in dirnames if not d.startswith(".") and d not in SKIP_DIR_NAMES
        )
        for filename in sorted(filenames):
            if filename.lower().endswith(".md") and not filename.startswith("."):
                md_files.append(Path(dirpath) / filename)

    for md_path in md_files:
        doc = parse_note_file(str(md_path), str(root))
        key = doc.note_id
        if key in notes:
            # Disambiguate rare duplicate titles using relative path stem
            key = doc.relative_path.rsplit(".", 1)[0].lower()
            doc.note_id = key
        notes[key] = doc

    return notes
