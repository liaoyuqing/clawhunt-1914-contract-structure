"""AC1: the six fixtures yield the expected clause_no sequence (exact, ordered).

Also checks the numbering families themselves (第一条 / 第1条 / 一、/ （一） /
1.1.1 / Article 1) and the documented boundaries of the heading detector.
"""
from __future__ import annotations

import pytest

from conftest import fixture_ids, load_case
from doc.structure import build_structure
from doc.structure.numbering import detect_number, normalise_clause_no


@pytest.mark.parametrize("fid", fixture_ids())
def test_clause_no_sequence_matches_expectation(fid):
    """The whole list is compared, so both order and duplicates matter."""
    pages, expected = load_case(fid)
    got = [clause.clause_no for clause in build_structure(pages).clauses]
    assert got == expected["clause_nos"], fid


@pytest.mark.parametrize("fid", fixture_ids())
def test_clause_count_matches_expectation(fid):
    pages, expected = load_case(fid)
    structure = build_structure(pages)
    assert len(structure.clauses) == len(expected["clause_nos"])
    assert len(structure.clauses) == len(expected["clause_headings"])


@pytest.mark.parametrize("fid", fixture_ids())
def test_clause_headings_match_expectation(fid):
    pages, expected = load_case(fid)
    structure = build_structure(pages)
    assert [c.heading for c in structure.clauses] == expected["clause_headings"]


@pytest.mark.parametrize("fid", fixture_ids())
def test_clause_numbers_are_unique(fid):
    """No clause is swallowed and no number opens two clauses."""
    pages, _expected = load_case(fid)
    numbers = [c.clause_no for c in build_structure(pages).clauses]
    assert len(numbers) == len(set(numbers)), numbers


@pytest.mark.parametrize("text,expected_no", [
    ("第一条 服务内容", "1"),
    ("第1条 服务内容", "1"),
    ("第十二条 违约责任", "12"),
    ("一、采购标的", "1"),
    ("二、交付时间与地点", "2"),
    ("1. 总则", "1"),
    ("1.1 目的", "1.1"),
    ("1.1.1 服务对象", "1.1.1"),
    ("Article 1 委托事项", "1"),
    ("Article 3 Security", "3"),
])
def test_numbering_families(text, expected_no):
    assert normalise_clause_no(text) == expected_no


def test_parenthesised_item_takes_the_current_top_level_number():
    """（一） is a level-2 heading, so it reads 1.1 inside clause 1."""
    assert detect_number("（一）公共区域").clause_no == "1.1"
    assert detect_number("（一）公共区域", current_top=2).clause_no == "2.1"
    assert detect_number("(二) 专属区域", current_top=2).clause_no == "2.2"


@pytest.mark.parametrize("text", [
    "乙方向甲方提供会员空间平台使用服务。",
    "12 台设备送至甲方指定场地。",
    "服务期限自 2026 年 3 月 1 日起。",
    "8:00 至 18:00 为服务时间。",
])
def test_body_lines_are_not_headings(text):
    assert detect_number(text) is None


def test_one_dotted_number_is_not_split_into_two():
    """Longest-first matching: 1.1.1 stays 1.1.1 and is never read as 1."""
    match = detect_number("1.1.1 服务对象")
    assert match.clause_no == "1.1.1"
    assert match.level == 3


def test_leading_zero_dotted_numbers_are_stripped():
    assert normalise_clause_no("01.02 术语") == "1.2"


def test_all_families_present_across_fixtures():
    """The six fixtures together exercise every family the requirement names."""
    seen = set()
    for fid in fixture_ids():
        pages, _expected = load_case(fid)
        for clause in build_structure(pages).clauses:
            seen.add(clause.clause_no)
    for wanted in ("1", "2", "1.1", "1.1.1", "2.1", "4"):
        assert wanted in seen
