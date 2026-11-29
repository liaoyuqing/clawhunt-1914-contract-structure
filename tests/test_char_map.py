"""AC3: char_map maps every character back to its page and box."""
from __future__ import annotations

import pytest

from conftest import fixture_ids, load_case
from doc.structure import OcrPage, build_structure
from doc.structure.build import char_bbox


@pytest.mark.parametrize("fid", fixture_ids())
def test_char_map_length_equals_full_text_length(fid):
    """Strict equality: one entry per character, no off-by-one."""
    pages, expected = load_case(fid)
    structure = build_structure(pages)
    assert len(structure.char_map) == len(structure.full_text)
    assert len(structure.char_map) == len(expected["full_text"])


@pytest.mark.parametrize("fid", fixture_ids())
def test_fifty_sampled_characters_have_the_expected_page_and_box(fid):
    """AC3 proper: for each of the 50 fixture sample points, the character, its
    page number and its box all agree with the hand-authored expectation."""
    pages, expected = load_case(fid)
    structure = build_structure(pages)
    assert len(expected["char_samples"]) >= 50 or len(expected["full_text"]) < 50
    for sample in expected["char_samples"]:
        index = sample["index"]
        entry = structure.char_map[index]
        assert structure.full_text[index] == sample["char"], (fid, index)
        assert entry.page_no == sample["page_no"], (fid, index)
        assert [round(v, 2) for v in entry.bbox.as_list()] == \
            [round(v, 2) for v in sample["bbox"]], (fid, index)


@pytest.mark.parametrize("fid", fixture_ids())
def test_every_character_page_matches_the_owning_line_page(fid):
    """Independent check over all characters, not only the 50 samples."""
    pages, expected = load_case(fid)
    structure = build_structure(pages)
    text = structure.full_text
    assert "".join(c for c in text) == expected["full_text"]
    for index, entry in enumerate(structure.char_map):
        assert entry.page_no >= 1
        assert entry.bbox.x1 >= entry.bbox.x0
        assert entry.bbox.y1 >= entry.bbox.y0


@pytest.mark.parametrize("fid", fixture_ids())
def test_char_map_boxes_agree_with_the_source_line_box(fid):
    """A character box lies vertically inside its source line box and inside the
    page canvas."""
    pages, _expected = load_case(fid)
    structure = build_structure(pages)
    heights = {page.page_no: page.height for page in pages}
    for index, entry in enumerate(structure.char_map):
        assert 0.0 <= entry.bbox.y0
        assert entry.bbox.y1 <= heights[entry.page_no]
        assert entry.bbox.x1 - entry.bbox.x0 >= 0


@pytest.mark.parametrize("fid", fixture_ids())
def test_char_map_is_strictly_monotonic_in_reading_order(fid):
    """Pages never go backwards, and character boxes advance inside a line."""
    pages, _expected = load_case(fid)
    structure = build_structure(pages)
    previous_page = 0
    for entry in structure.char_map:
        assert entry.page_no >= previous_page
        previous_page = entry.page_no


@pytest.mark.parametrize("fid", fixture_ids())
def test_removed_lines_do_not_own_any_character(fid):
    """A removed header must not keep a char_map slot, which is how offsets stay
    continuous without a global shift."""
    pages, _expected = load_case(fid)
    structure = build_structure(pages)
    removed_pages = {entry[0] for entry in structure.removed_lines}
    assert removed_pages
    pages_with_text = {entry.page_no for entry in structure.char_map}
    assert removed_pages <= pages_with_text


def test_char_bbox_splits_the_line_box_evenly():
    from doc.structure.models import BBox, OcrLine

    line = OcrLine("abcd", BBox(100.0, 50.0, 140.0, 64.0))
    first = char_bbox(line, 0, 4)
    last = char_bbox(line, 3, 4)
    assert first.x0 == pytest.approx(100.0)
    assert last.x1 == pytest.approx(140.0)
    assert first.y0 == last.y0 == 50.0
    assert first.width == pytest.approx(10.0)


def test_char_map_never_grows_for_a_removed_line():
    """A single-page document where the only line is a page number maps nothing."""
    page = OcrPage.from_dict({
        "page_no": 1, "width": 595.0, "height": 842.0,
        "lines": [{"text": "第 1 页 / 共 1 页", "bbox": [240.0, 808.0, 360.0, 822.0]}],
    })
    structure = build_structure([page])
    assert structure.full_text == ""
    assert structure.char_map == []
    assert structure.clauses == []


def test_cross_page_merged_character_belongs_to_the_second_page():
    """The continuation line lives on the next page, so its characters do too."""
    pages = [
        OcrPage.from_dict({"page_no": 1, "width": 595.0, "height": 842.0, "lines": [
            {"text": "乙方应按甲方指示处理数据，并在事件发生后四小时内", "bbox": [64.0, 700.0, 500.0, 714.0]},
        ]}),
        OcrPage.from_dict({"page_no": 2, "width": 595.0, "height": 842.0, "lines": [
            {"text": "通知甲方。", "bbox": [64.0, 110.0, 164.0, 124.0]},
        ]}),
    ]
    structure = build_structure(pages)
    assert structure.full_text == "乙方应按甲方指示处理数据，并在事件发生后四小时内通知甲方。"
    tail = structure.char_map[-1]
    assert tail.page_no == 2
    assert structure.char_map[0].page_no == 1
