"""Cross-page merging (rule 3), clause slicing and negative controls.

Each rule has a positive case and a reverse case: the reverse control proves the
check can fail, so a green run is evidence rather than a coincidence.
"""
from __future__ import annotations

import pytest

from conftest import fixture_ids, load_case
from doc.structure import OcrPage, build_structure
from doc.structure.build import should_merge_across_pages
from doc.structure.models import BBox, OcrLine


def make_line(text, y=110.0, height=14.0):
    return OcrLine(text, BBox(64.0, y, 64.0 + 11.0 * len(text), y + height))


def test_merge_happens_when_both_conditions_hold():
    assert should_merge_across_pages(make_line("乙方应提供版本升级，并"), make_line("通知甲方。"))


def test_no_merge_when_the_previous_line_ends_with_a_full_stop():
    assert not should_merge_across_pages(make_line("乙方应提供版本升级。"), make_line("通知甲方。"))


def test_no_merge_when_the_previous_line_ends_with_a_semicolon():
    assert not should_merge_across_pages(make_line("甲方应支付费用；"), make_line("通知甲方。"))


def test_no_merge_when_the_next_line_opens_a_clause():
    assert not should_merge_across_pages(make_line("乙方应提供版本升级，并"), make_line("第三条 通知"))
    assert not should_merge_across_pages(make_line("乙方应提供版本升级，并"), make_line("Article 3 Notice"))
    assert not should_merge_across_pages(make_line("乙方应提供版本升级，并"), make_line("（一）通知"))


def test_no_merge_when_no_previous_line_exists():
    assert not should_merge_across_pages(None, make_line("通知甲方。"))


def test_no_merge_when_line_heights_differ_by_more_than_the_guard():
    """A display line or a stamp is never glued to body text."""
    assert not should_merge_across_pages(make_line("标题文字", height=40.0), make_line("通知甲方。"))


def merged_document():
    return [
        OcrPage.from_dict({"page_no": 1, "width": 595.0, "height": 842.0, "lines": [
            {"text": "第一条 服务内容", "bbox": [64.0, 110.0, 240.0, 124.0]},
            {"text": "乙方负责平台运营，并在事件发生后四小时内", "bbox": [64.0, 136.0, 500.0, 150.0]},
        ]}),
        OcrPage.from_dict({"page_no": 2, "width": 595.0, "height": 842.0, "lines": [
            {"text": "通知甲方。", "bbox": [64.0, 110.0, 164.0, 124.0]},
            {"text": "甲方应配合提供必要资料。", "bbox": [64.0, 136.0, 400.0, 150.0]},
        ]}),
    ]


def test_merged_paragraph_is_one_line_in_full_text():
    structure = build_structure(merged_document())
    assert "四小时内通知甲方。" in structure.full_text
    assert "四小时内\n通知甲方" not in structure.full_text


def test_merged_clause_spans_two_pages():
    structure = build_structure(merged_document())
    clause = structure.clauses[0]
    assert clause.page_from == 1
    assert clause.page_to == 2
    assert clause.text.startswith("乙方负责平台运营")
    assert "四小时内通知甲方。" in clause.text
    body_lines = clause.text.split("\n")
    assert body_lines[0].endswith("四小时内通知甲方。")


def test_merge_is_blocked_by_a_terminal_full_stop_across_pages():
    pages = merged_document()
    pages[0].lines[1].text = "乙方负责平台运营。"
    structure = build_structure(pages)
    assert "运营。\n通知甲方。" in structure.full_text
    assert structure.clauses[0].page_to == 2


def test_clause_text_is_a_slice_of_full_text():
    """clause.text == full_text[char_start:char_end] with the heading line first."""
    for fid in fixture_ids():
        pages, _expected = load_case(fid)
        structure = build_structure(pages)
        for clause in structure.clauses:
            window = structure.full_text[clause.char_start:clause.char_end]
            assert window.startswith(clause.heading), (fid, clause.clause_no)
            assert window.split("\n", 1)[-1].strip() == clause.text or not clause.text


def test_clause_ranges_do_not_overlap_and_are_increasing():
    for fid in fixture_ids():
        pages, _expected = load_case(fid)
        structure = build_structure(pages)
        ends = []
        previous_end = -1
        for clause in structure.clauses:
            assert clause.char_start >= previous_end
            assert clause.char_end > clause.char_start
            previous_end = clause.char_end


def test_clause_pages_are_within_the_document():
    for fid in fixture_ids():
        pages, _expected = load_case(fid)
        structure = build_structure(pages)
        for clause in structure.clauses:
            assert 1 <= clause.page_from <= len(pages)
            assert clause.page_from <= clause.page_to <= len(pages)


def test_negative_control_a_wrong_expected_sequence_fails():
    """Reverse control: a deliberately shifted expectation is rejected."""
    pages, expected = load_case("contract-03-dotted")
    wrong = list(expected["clause_nos"])
    wrong[2], wrong[3] = wrong[3], wrong[2]
    got = [c.clause_no for c in build_structure(pages).clauses]
    assert got == expected["clause_nos"]
    assert got != wrong


def test_negative_control_untrimmed_headers_would_be_caught():
    """Reverse control: keeping the header text produces a different full_text."""
    pages, expected = load_case("contract-01-article")
    structure = build_structure(pages)
    polluted = structure.full_text.replace(
        structure.full_text.split("\n")[0],
        expected["removed_texts"][0] + "\n" + structure.full_text.split("\n")[0],
        1,
    )
    assert polluted != expected["full_text"]
    assert structure.full_text == expected["full_text"]


def test_negative_control_a_missing_newline_is_detected():
    """Reverse control: dropping one newline breaks both text and char_map length."""
    pages, expected = load_case("contract-02-cn-item")
    structure = build_structure(pages)
    shortened = structure.full_text.replace("\n", "", 1)
    assert len(shortened) != len(structure.char_map)
    assert structure.full_text == expected["full_text"]
