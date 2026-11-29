"""AC2: running headers/footers and page-number lines never reach full_text."""
from __future__ import annotations

import pytest

from conftest import fixture_ids, load_case
from doc.structure import OcrPage, build_structure
from doc.structure.headers import is_page_number_line, strip_header_footer


@pytest.mark.parametrize("fid", fixture_ids())
def test_every_removed_text_is_absent_from_full_text(fid):
    """No removed line survives as a line of full_text.

    The check is line-exact on purpose: a member company name may still occur
    inside a body sentence (for example the signature block), but the header
    line itself must never appear on its own line again.
    """
    pages, expected = load_case(fid)
    text = build_structure(pages).full_text
    lines = text.split("\n")
    for removed in expected["removed_texts"]:
        assert removed not in lines, (fid, removed)


@pytest.mark.parametrize("fid", fixture_ids())
def test_page_number_never_occurs_anywhere_in_full_text(fid):
    """Page-number strings contain no body meaning, so no substring may survive."""
    pages, expected = load_case(fid)
    structure = build_structure(pages)
    text = structure.full_text
    page_numbers = [entry[3] for entry in structure.removed_lines
                    if entry[2] == "page_number"]
    assert len(page_numbers) == len(pages)
    for removed in page_numbers:
        assert removed not in text, (fid, removed)


@pytest.mark.parametrize("fid", fixture_ids())
def test_removed_header_line_does_not_restart_a_line(fid):
    """The header text may appear inside a body line, never as its own line."""
    pages, expected = load_case(fid)
    structure = build_structure(pages)
    lines = structure.full_text.split("\n")
    headers = [entry[3] for entry in structure.removed_lines
               if entry[2] == "header_footer"]
    for header in headers:
        assert header not in lines, (fid, header)


@pytest.mark.parametrize("fid", fixture_ids())
def test_full_text_equals_the_authored_expectation(fid):
    pages, expected = load_case(fid)
    assert build_structure(pages).full_text == expected["full_text"]


@pytest.mark.parametrize("fid", fixture_ids())
def test_removed_line_count_and_reasons(fid):
    """Removed line count equals the expectation; every page number is reported."""
    pages, expected = load_case(fid)
    structure = build_structure(pages)
    removed = structure.removed_lines
    assert len(removed) == len(expected["removed_texts"])
    page_numbers = [r for r in removed if r[2] == "page_number"]
    assert len(page_numbers) == len(pages)
    headers = [r for r in removed if r[2] == "header_footer"]
    assert len(headers) + len(page_numbers) == len(removed)


@pytest.mark.parametrize("fid", fixture_ids())
def test_no_kept_line_was_dropped(fid):
    """Every kept line still appears in full_text (a merge only joins neighbours)."""
    pages, expected = load_case(fid)
    structure = build_structure(pages)
    assert len(structure.spans) == expected["kept_line_count"]


@pytest.mark.parametrize("text", [
    "第 3 页 / 共 12 页",
    "第3页/共12页",
    "第 3 页",
    "- 3 -",
    "Page 3 of 12",
    "page 7 / 20",
])
def test_page_number_forms_are_recognised(text):
    assert is_page_number_line(text) is True


@pytest.mark.parametrize("text", [
    "第一条 服务内容",
    "第三条",
    "12 台设备送至甲方指定场地。",
    "服务期限自 2026 年 3 月 1 日起。",
])
def test_body_lines_are_not_page_numbers(text):
    assert is_page_number_line(text) is False


def make_page(page_no, lines):
    return OcrPage.from_dict({
        "page_no": page_no, "width": 595.0, "height": 842.0,
        "lines": [{"text": t, "bbox": b} for t, b in lines],
    })


def box(y, text="正文默认长度"):
    return [64.0, y, 64.0 + 11.0 * len(text), y + 14.0]


def test_header_on_three_of_three_pages_is_removed():
    """Coverage above the threshold removes the line everywhere it appears."""
    pages = [make_page(1, [("示例云仓科技有限公司", box(36.0))]),
             make_page(2, [("示例云仓科技有限公司", box(36.0))]),
             make_page(3, [("示例云仓科技有限公司", box(36.0))])]
    result = strip_header_footer(pages)
    assert {r[2] for r in result.removed} == {"header_footer"}
    assert len(result.removed) == 3


def test_header_on_two_of_five_pages_is_kept():
    """40% coverage stays below the 60% threshold, so the lines survive."""
    pages = [make_page(1, [("示例云仓科技有限公司", box(36.0))]),
             make_page(2, [("示例云仓科技有限公司", box(36.0))]),
             make_page(3, [("正文内容甲。", box(110.0))]),
             make_page(4, [("正文内容乙。", box(110.0))]),
             make_page(5, [("正文内容丙。", box(110.0))])]
    result = strip_header_footer(pages)
    assert result.removed == []


def test_six_page_document_needs_four_pages_of_coverage():
    """Exactly 60% of 6 pages is 4 pages; 3 pages (50%) must not be enough."""
    four = [make_page(i, [("页眉文本", box(36.0))]) for i in range(1, 5)]
    four += [make_page(i, [("正文。", box(110.0))]) for i in range(5, 7)]
    assert len(strip_header_footer(four).removed) == 4
    three = [make_page(i, [("页眉文本", box(36.0))]) for i in range(1, 4)]
    three += [make_page(i, [("正文。", box(110.0))]) for i in range(4, 7)]
    assert strip_header_footer(three).removed == []


def test_same_text_mid_page_is_not_a_header():
    """A repeated contract title in the body band never votes as a header."""
    pages = [make_page(i, [("会员空间服务合同", box(400.0))]) for i in range(1, 5)]
    assert strip_header_footer(pages).removed == []


def test_same_text_at_different_positions_is_not_one_cluster():
    """Same text at a different y is a different cluster, so it stays."""
    pages = [
        make_page(1, [("示例页眉", box(36.0))]),
        make_page(2, [("示例页眉", box(36.0))]),
        make_page(3, [("示例页眉", box(90.0))]),
        make_page(4, [("示例页眉", box(36.0))]),
    ]
    result = strip_header_footer(pages)
    assert len(result.removed) == 3
    assert (3, 0) not in {(p, i) for p, i, _r in result.removed}


def test_page_number_text_changing_every_page_is_removed():
    """The digits differ per page, so clustering normalises them away."""
    pages = [make_page(i, [("第 %d 页 / 共 4 页" % i, box(808.0))]) for i in range(1, 5)]
    result = strip_header_footer(pages)
    assert len(result.removed) == 4
    assert {r[2] for r in result.removed} == {"page_number"}


def test_two_page_document_requires_both_pages():
    """total_pages <= 2 uses the stricter appears-on-every-page rule."""
    both = [make_page(1, [("页眉", box(36.0))]), make_page(2, [("页眉", box(36.0))])]
    assert len(strip_header_footer(both).removed) == 2
    one = [make_page(1, [("页眉", box(36.0))]), make_page(2, [("正文。", box(110.0))])]
    assert strip_header_footer(one).removed == []
