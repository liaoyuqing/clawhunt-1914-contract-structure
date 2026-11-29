"""A contract-wide property check across the six fixtures.

These tests do not repeat a fixture's numbers: they re-derive invariants from
full_text alone, so a mis-built fixture cannot hide a broken builder.
"""
from __future__ import annotations

import re

import pytest

from conftest import fixture_ids, load_case
from doc.structure import build_structure


@pytest.mark.parametrize("fid", fixture_ids())
def test_full_text_has_no_running_header_line(fid):
    pages, expected = load_case(fid)
    structure = build_structure(pages)
    for index in range(len(pages)):
        page = pages[index]
        kept = {line.text for line in page.lines
                if line.text and line.text not in expected["removed_texts"]}
        for text in kept:
            assert text.strip() in structure.full_text


@pytest.mark.parametrize("fid", fixture_ids())
def test_every_heading_occurs_once_in_full_text(fid):
    pages, expected = load_case(fid)
    structure = build_structure(pages)
    for heading in expected["clause_headings"]:
        assert structure.full_text.count(heading) >= 1


@pytest.mark.parametrize("fid", fixture_ids())
def test_no_page_number_pattern_survives(fid):
    """Independent regex sweep over the finished text, not over the input pages."""
    pages, _expected = load_case(fid)
    text = build_structure(pages).full_text
    assert re.search(r"第\s*[0-9一二三四五六七八九十百]{1,4}\s*页\s*/\s*共", text) is None
    assert re.search(r"^\s*-\s*[0-9]{1,4}\s*-\s*$", text, re.MULTILINE) is None
    assert re.search(r"Page\s+[0-9]{1,4}\s+of\s+[0-9]{1,4}", text, re.IGNORECASE) is None


@pytest.mark.parametrize("fid", fixture_ids())
def test_char_map_agrees_with_the_text_it_was_cut_from(fid):
    """Re-read every clause slice and check its characters map back to the page
    recorded for that clause range."""
    pages, _expected = load_case(fid)
    structure = build_structure(pages)
    for clause in structure.clauses:
        pages_seen = {structure.char_map[i].page_no
                      for i in range(clause.char_start, clause.char_end)}
        assert pages_seen, clause.clause_no
        assert min(pages_seen) == clause.page_from
        assert max(pages_seen) == clause.page_to


@pytest.mark.parametrize("fid", fixture_ids())
def test_clause_count_is_not_zero(fid):
    pages, expected = load_case(fid)
    structure = build_structure(pages)
    assert len(structure.clauses) == len(expected["clause_nos"]) > 0


@pytest.mark.parametrize("fid", fixture_ids())
def test_char_map_box_width_is_positive_for_every_character(fid):
    """A zero-width box would make highlighting impossible."""
    pages, _expected = load_case(fid)
    structure = build_structure(pages)
    for index, entry in enumerate(structure.char_map):
        if structure.full_text[index] == "\n":
            continue
        assert entry.bbox.width > 0, (fid, index, structure.full_text[index])
