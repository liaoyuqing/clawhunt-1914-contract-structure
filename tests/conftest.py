"""Shared pytest fixtures for the DOC-009 structure tests."""
from __future__ import annotations

import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from doc.structure import OcrPage, build_structure  # noqa: E402

FIXTURES = os.path.join(ROOT, "tests", "fixtures", "doc9")


def load_json(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as fh:
        return json.load(fh)


def fixture_ids():
    return [item["id"] for item in load_json("index.json")["fixtures"]]


@pytest.fixture(scope="session")
def index():
    return load_json("index.json")["fixtures"]


def load_case(fid):
    pages_raw = load_json(fid + ".pages.json")
    expected = load_json(fid + ".expected.json")
    pages = [OcrPage.from_dict(p) for p in pages_raw["pages"]]
    return pages, expected


@pytest.fixture(scope="session", params=fixture_ids())
def case(request):
    pages, expected = load_case(request.param)
    structure = build_structure(pages)
    return request.param, pages, expected, structure
