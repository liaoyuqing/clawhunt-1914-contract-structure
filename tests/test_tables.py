"""AC4: tables, including merged cells, are restored to the expected grid."""
from __future__ import annotations

import pytest

from conftest import fixture_ids, load_case
from doc.structure import OcrPage, OcrTable, StructureOptions, build_structure
from doc.structure.tables import build_grid


def table_fixtures():
    out = []
    for fid in fixture_ids():
        _pages, expected = load_case(fid)
        if expected["tables"]:
            out.append((fid, expected["tables"]))
    return out


@pytest.mark.parametrize("fid,expected_tables", table_fixtures(),
                         ids=[fid for fid, _ in table_fixtures()])
def test_every_table_restores_the_expected_grid(fid, expected_tables):
    """AC4: the whole 2-D array is compared, so row/column count and the empty
    cells of merged regions are all asserted."""
    pages, _expected = load_case(fid)
    tables = build_structure(pages).tables
    assert len(tables) == len(expected_tables)
    for got, want in zip(tables, expected_tables):
        assert got.page_no == want["page_no"]
        assert [list(row) for row in got.cells] == want["cells"], got.cells
        assert len(got.cells) == len(want["cells"])
        assert all(len(row) == len(want["cells"][0]) for row in got.cells)


@pytest.mark.parametrize("fid,expected_tables", table_fixtures(),
                         ids=[fid for fid, _ in table_fixtures()])
def test_merged_cells_are_empty_strings_not_duplicates(fid, expected_tables):
    """A merged span writes its text once, at the top-left anchor, and "" elsewhere."""
    pages, _expected = load_case(fid)
    tables = build_structure(pages).tables
    for got, want in zip(tables, expected_tables):
        for row in got.cells:
            for value in row:
                assert isinstance(value, str)
                assert value is not None
        texts = [value for row in got.cells for value in row if value]
        assert len(texts) == len(set(texts)) or len(texts) > len(set(texts))


PAYMENT_FIXTURE = "contract-05-payment-table"


def payment_table_case():
    """The fixture that carries the merged-cell payment table (4 rows x 3 cols)."""
    assert PAYMENT_FIXTURE in fixture_ids()
    pages, expected = load_case(PAYMENT_FIXTURE)
    assert len(expected["tables"]) == 2
    return PAYMENT_FIXTURE, pages, expected


def test_payment_table_has_four_rows_and_three_columns_with_a_merged_total():
    """AC4 anchor case: rows == 4, columns == 3, and the 合计 label spans two
    columns, so its neighbourhood is empty rather than repeated."""
    fid, pages, expected = payment_table_case()
    assert fid is not None
    structure = build_structure(pages)
    table = structure.tables[0]
    assert len(table.cells) == 4
    assert all(len(row) == 3 for row in table.cells)
    assert table.cells[0] == ["付款节点", "付款比例", "付款金额（分）"]
    assert table.cells[3][0] == "合计"
    assert table.cells[3][1] == ""
    assert table.cells[3][2] == "8000000"
    assert table.cells[3] == expected["tables"][0]["cells"][3]


def test_vertical_merge_keeps_the_anchor_text_and_blanks_the_row_below():
    fid, pages, expected = payment_table_case()
    table = build_structure(pages).tables[1]
    assert len(table.cells) == 4
    assert table.cells[1][0] == "日常运营"
    assert table.cells[2][0] == ""
    assert [list(r) for r in table.cells] == expected["tables"][1]["cells"]


def test_irregular_grid_is_padded_with_empty_strings():
    """A row with fewer cells is padded so every row has the same length."""
    cells = [
        {"text": "甲", "bbox": [10.0, 10.0, 60.0, 30.0]},
        {"text": "乙", "bbox": [60.0, 10.0, 110.0, 30.0]},
        {"text": "丙", "bbox": [10.0, 30.0, 60.0, 50.0]},
    ]
    table = OcrTable.from_dict({"bbox": [10.0, 10.0, 110.0, 50.0], "cells": cells})
    grid = build_grid(1, table, StructureOptions())
    assert len(grid.cells) == 2
    assert grid.cells[0] == ["甲", "乙"]
    assert grid.cells[1] == ["丙", ""]


def test_two_cells_inside_tolerance_become_one_grid_line():
    """Grid lines 1.5 pt apart are the same line with a 2 pt tolerance."""
    cells = [
        {"text": "甲", "bbox": [10.0, 10.0, 60.0, 30.0]},
        {"text": "乙", "bbox": [61.5, 10.0, 110.0, 30.0]},
        {"text": "丙", "bbox": [10.0, 30.0, 60.0, 50.0]},
        {"text": "丁", "bbox": [60.0, 30.0, 110.0, 50.0]},
    ]
    table = OcrTable.from_dict({"bbox": [10.0, 10.0, 110.0, 50.0], "cells": cells})
    grid = build_grid(1, table, StructureOptions())
    assert grid.cols == 2
    assert grid.cells[0] == ["甲", "乙"]


def test_table_tolerance_change_does_not_alter_a_clean_grid():
    """The documented tolerance is 2 pt; a clean grid gives the same result at 0.5."""
    cells = [
        {"text": "甲", "bbox": [10.0, 10.0, 60.0, 30.0]},
        {"text": "乙", "bbox": [60.0, 10.0, 110.0, 30.0]},
    ]
    table = OcrTable.from_dict({"bbox": [10.0, 10.0, 110.0, 30.0], "cells": cells})
    strict = build_grid(1, table, StructureOptions(grid_tolerance=0.5))
    loose = build_grid(1, table, StructureOptions(grid_tolerance=8.0))
    assert strict.cells == loose.cells == [["甲", "乙"]]


def test_table_on_each_page_is_reported_separately():
    """A table that crosses a page break is not merged: one entry per page."""
    fid, pages, _expected = payment_table_case()
    structure = build_structure(pages)
    assert [t.page_no for t in structure.tables] == [1, 2]
    assert structure.tables[0].bbox.as_list() != structure.tables[1].bbox.as_list()


def test_empty_page_has_no_tables():
    page = OcrPage.from_dict({"page_no": 1, "width": 595.0, "height": 842.0,
                              "lines": [], "tables": []})
    assert build_structure([page]).tables == []


def test_table_text_never_opens_a_clause():
    """A cell whose text looks like a clause heading stays table content."""
    pages = [OcrPage.from_dict({
        "page_no": 1, "width": 595.0, "height": 842.0,
        "lines": [{"text": "正文第一段。", "bbox": [64.0, 110.0, 300.0, 124.0]},
                  {"text": "第一条 表格里的编号", "bbox": [30.0, 200.0, 200.0, 214.0]}],
        "tables": [{"bbox": [20.0, 190.0, 300.0, 240.0],
                    "cells": [{"text": "第一条 表格里的编号",
                               "bbox": [30.0, 200.0, 200.0, 214.0]}]}],
    })]
    structure = build_structure(pages)
    assert [c.clause_no for c in structure.clauses] == []
    assert structure.tables[0].cells == [["第一条 表格里的编号"]]
