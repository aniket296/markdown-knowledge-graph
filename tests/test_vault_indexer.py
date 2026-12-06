"""Unit tests for src/core/vault_indexer.py."""

from __future__ import annotations

from pathlib import Path

from src.core.vault_indexer import index_vault, parse_note_file


def test_index_vault_skips_hidden_dirs_and_indexes_subfolders(sample_vault_dir: Path) -> None:
    notes = index_vault(str(sample_vault_dir))
    assert len(notes) == 5
    assert "should not be indexed" not in notes
    assert "index" in notes
    assert "alpha note" in notes
    assert notes["alpha note"].folder == "concepts"
    assert notes["gamma note"].folder == "projects"
    assert notes["index"].folder == ""


def test_parse_yaml_frontmatter_and_inline_tags_ignore_code_blocks(sample_vault_dir: Path) -> None:
    notes = index_vault(str(sample_vault_dir))
    idx = notes["index"]

    assert idx.title == "Index"
    assert idx.aliases == ["Home Page"]
    # YAML tags + inline tags normalized without leading '#'
    assert "moc" in idx.tags
    assert "overview" in idx.tags
    assert "knowledge" in idx.tags
    assert "pkm/core" in idx.tags
    # Code block content must not leak into tags or links
    assert "not_a_tag_in_code" not in idx.tags
    assert not any(link.target_title == "Code Fake Link" for link in idx.outgoing_links)


def test_parse_wikilinks_extracts_alias_heading_and_line_numbers(sample_vault_dir: Path) -> None:
    notes = index_vault(str(sample_vault_dir))
    links = notes["index"].outgoing_links

    assert len(links) == 3

    alias_link = next(l for l in links if l.target_title == "Alpha Note")
    assert alias_link.display_text == "Alpha Display"
    assert alias_link.heading_anchor == ""
    assert alias_link.line_number == 9

    heading_link = next(l for l in links if l.target_title == "Beta Note")
    assert heading_link.heading_anchor == "Deep Dive"
    assert heading_link.display_text == "Beta Note"
    assert heading_link.line_number == 9

    ghost_link = next(l for l in links if l.target_title == "Ghost Target")
    assert ghost_link.line_number == 10


def test_malformed_yaml_frontmatter_falls_back_gracefully(tmp_path: Path) -> None:
    broken = tmp_path / "Broken Note.md"
    broken.write_text(
        "---\n"
        "title: [unclosed yaml\n"
        "---\n\n"
        "Body with [[Target]] and #validtag\n",
        encoding="utf-8",
    )
    doc = parse_note_file(str(broken), str(tmp_path))
    assert doc.title == "Broken Note"
    assert doc.tags == ["validtag"]
    assert len(doc.outgoing_links) == 1
    assert doc.outgoing_links[0].target_title == "Target"
    assert doc.word_count >= 4
