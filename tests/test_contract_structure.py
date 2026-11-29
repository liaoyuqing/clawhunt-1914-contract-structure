"""Non-functional guarantees: purity, determinism, and a wide-page performance check."""
from __future__ import annotations

import json
import time

import pytest

from conftest import fixture_ids, load_case
from doc.structure import OcrPage, build_structure


@pytest.mark.parametrize("fid", fixture_ids())
def test_two_runs_produce_identical_json(fid):
    """No randomness and no time dependency: the serialised output is byte-identical."""
    pages, _expected = load_case(fid)
    first = json.dumps(build_structure(pages).as_dict(), ensure_ascii=False, sort_keys=True)
    second = json.dumps(build_structure(pages).as_dict(), ensure_ascii=False, sort_keys=True)
    assert first == second


@pytest.mark.parametrize("fid", fixture_ids())
def test_input_pages_are_not_mutated(fid):
    """The builder is a pure function: the caller's OcrPage list is untouched."""
    pages, _expected = load_case(fid)
    before = json.dumps([[p.page_no, [l.text for l in p.lines],
                          [l.bbox.as_list() for l in p.lines]] for p in pages],
                        ensure_ascii=False, sort_keys=True)
    build_structure(pages)
    after = json.dumps([[p.page_no, [l.text for l in p.lines],
                         [l.bbox.as_list() for l in p.lines]] for p in pages],
                       ensure_ascii=False, sort_keys=True)
    assert before == after


def wide_document(pages=100):
    out = []
    for page_no in range(1, pages + 1):
        lines = []
        if page_no > 1:
            lines.append({"text": "示例云仓科技有限公司", "bbox": [64.0, 36.0, 284.0, 50.0]})
        if page_no == 1:
            lines.append({"text": "第一百页合同", "bbox": [64.0, 110.0, 220.0, 124.0]})
        lines.append({"text": "第 %d 条 批量条款" % page_no,
                      "bbox": [64.0, 160.0, 240.0, 174.0]})
        for row in range(12):
            lines.append({"text": "正文第 %d 行，用于构造较长的页面内容。" % row,
                          "bbox": [64.0, 186.0 + row * 26.0, 470.0, 200.0 + row * 26.0]})
        lines.append({"text": "第 %d 页 / 共 %d 页" % (page_no, pages),
                      "bbox": [240.0, 808.0, 360.0, 822.0]})
        out.append({"page_no": page_no, "width": 595.0, "height": 842.0, "lines": lines})
    return [OcrPage.from_dict(p) for p in out]


def test_hundred_page_document_builds_in_under_three_seconds():
    pages = wide_document(100)
    started = time.perf_counter()
    structure = build_structure(pages)
    elapsed = time.perf_counter() - started
    assert len(structure.clauses) == 100
    assert len(structure.char_map) == len(structure.full_text)
    assert elapsed < 3.0, elapsed


def test_empty_page_list_returns_empty_structure():
    structure = build_structure([])
    assert structure.full_text == ""
    assert structure.char_map == []
    assert structure.clauses == []
    assert structure.tables == []


def test_single_page_without_headers_still_builds():
    page = OcrPage.from_dict({
        "page_no": 1, "width": 595.0, "height": 842.0,
        "lines": [{"text": "一、总则", "bbox": [64.0, 110.0, 160.0, 124.0]},
                  {"text": "本协议自签订之日起生效。", "bbox": [64.0, 136.0, 320.0, 150.0]}],
    })
    structure = build_structure(page and [page])
    assert [c.clause_no for c in structure.clauses] == ["1"]
    assert structure.char_map[0].page_no == 1


def test_structure_as_dict_is_json_serialisable():
    pages, _expected = load_case("contract-05-payment-table")
    payload = build_structure(pages).as_dict()
    text = json.dumps(payload, ensure_ascii=False)
    restored = json.loads(text)
    assert restored["full_text"] == payload["full_text"]
    assert len(restored["char_map"]) == len(restored["full_text"])
    assert restored["char_map"][0][0] == 1
    assert restored["tables"][0]["cells"][3] == ["合计", "", "8000000"]
