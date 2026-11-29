"""Input contract, glyph boxes and table edge cases (AC3/AC4 hardening)."""
from __future__ import annotations

import pytest

from doc.structure import OcrPage, build_structure
from doc.structure.models import BBox, OcrLine


def page(lines, page_no=1, width=595.0, height=842.0, tables=None):
    return OcrPage.from_dict({"page_no": page_no, "width": width,
                              "height": height, "lines": lines,
                              "tables": tables or []})


def test_supplied_glyph_boxes_are_used_verbatim():
    """When the OCR stage ships a glyph box per character the mapping is exact:
    the char_map box equals the supplied box, not a uniform split."""
    glyphs = [
        {"text": "甲", "bbox": [64.0, 110.0, 78.0, 124.0]},
        {"text": "方", "bbox": [78.0, 110.0, 92.0, 124.0]},
        {"text": "签", "bbox": [95.0, 110.0, 109.0, 124.0]},
    ]
    structure = build_structure([page([
        {"text": "甲方签", "bbox": [64.0, 110.0, 109.0, 124.0], "chars": glyphs},
    ])])
    assert structure.full_text == "甲方签"
    for index, glyph in enumerate(glyphs):
        entry = structure.char_map[index]
        assert entry.page_no == 1
        assert entry.bbox.as_list() == glyph["bbox"]


def test_glyph_boxes_beat_the_uniform_estimate_when_they_differ():
    """A non-uniform glyph layout must not be flattened to equal widths."""
    glyphs = [
        {"text": "i", "bbox": [64.0, 110.0, 67.0, 124.0]},
        {"text": "W", "bbox": [67.0, 110.0, 86.0, 124.0]},
    ]
    structure = build_structure([page([
        {"text": "iW", "bbox": [64.0, 110.0, 86.0, 124.0], "chars": glyphs},
    ])])
    widths = [entry.bbox.width for entry in structure.char_map]
    assert widths == [3.0, 19.0]


@pytest.mark.parametrize("chars", [
    [],
    [{"text": "甲", "bbox": [64.0, 110.0, 78.0, 124.0]}],
    [{"text": "乙", "bbox": [64.0, 110.0, 78.0, 124.0]},
     {"text": "丙", "bbox": [78.0, 110.0, 92.0, 124.0]}],
])
def test_missing_or_mismatched_glyphs_fall_back_to_the_estimate(chars):
    """Partial or inconsistent glyph lists are ignored as a whole, never mixed."""
    line = {"text": "甲方", "bbox": [64.0, 110.0, 92.0, 124.0]}
    if chars:
        line["chars"] = chars
    structure = build_structure([page([line])])
    assert len(structure.char_map) == 2
    assert structure.char_map[0].bbox.as_list() == [64.0, 110.0, 78.0, 124.0]
    assert structure.char_map[1].bbox.as_list() == [78.0, 110.0, 92.0, 124.0]


@pytest.mark.parametrize("bad_page,match", [
    ({"width": 595.0, "height": 842.0, "lines": []}, "page_no"),
    ({"page_no": 1, "lines": []}, "width"),
    ({"page_no": 1, "width": 0.0, "height": 842.0, "lines": []}, "positive"),
    ({"page_no": 1, "width": 595.0, "height": 842.0, "lines": "x"}, "list"),
    ({"page_no": 1, "width": 595.0, "height": 842.0,
      "lines": [{"text": "无框"}]}, "bbox"),
])
def test_malformed_page_input_raises_a_named_error(bad_page, match):
    """Malformed upstream data fails loudly with the offending field, instead of
    letting None leak into full_text or char_map."""
    with pytest.raises(ValueError) as info:
        OcrPage.from_dict(bad_page)
    assert match in str(info.value)


def test_build_structure_rejects_non_page_objects():
    with pytest.raises(TypeError):
        build_structure([{"page_no": 1}])


def test_blank_lines_never_occupy_a_character_slot():
    structure = build_structure([page([
        {"text": "", "bbox": [64.0, 110.0, 64.0, 124.0]},
        {"text": "正文", "bbox": [64.0, 130.0, 92.0, 144.0]},
    ])])
    assert structure.full_text == "正文"
    assert len(structure.char_map) == 2


def test_merged_span_covers_exactly_the_declared_slots():
    """A horizontally merged cell blanks every covered slot and keeps the text
    only at the top-left anchor."""
    table = {"bbox": [70.0, 300.0, 470.0, 352.0], "cells": [
        {"text": "合计", "bbox": [70.0, 326.0, 270.0, 352.0]},
        {"text": "8000000", "bbox": [270.0, 326.0, 470.0, 352.0]},
        {"text": "项目", "bbox": [70.0, 300.0, 170.0, 326.0]},
        {"text": "金额", "bbox": [170.0, 300.0, 270.0, 326.0]},
        {"text": "备注", "bbox": [270.0, 300.0, 470.0, 326.0]},
    ]}
    structure = build_structure([page([], tables=[table])])
    cells = structure.tables[0].cells
    assert cells == [["项目", "金额", "备注"], ["合计", "", "8000000"]]
    assert all(value is not None for row in cells for value in row)
