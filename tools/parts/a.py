"""Build the six OcrPage fixtures and their expected outputs (order 1914).

Every contract below is fictional: company and person names start with the word
for "example" plus invented wording, and all amounts are invented. The script
writes, per fixture,
  tests/fixtures/doc9/<id>.pages.json     the OcrPage[] input (geometry only)
  tests/fixtures/doc9/<id>.expected.json  the hand-authored expectation:
        clause_nos, clause_headings, removed_texts, kept_line_count,
        full_text, 50 char_map sample points, expected table grids.
The expectation is derived from the authored line roles (which lines are running
headers, which line is a page number, where a paragraph continues across pages),
never from the implementation under test.

Run:  python tools/make_fixtures.py
"""
from __future__ import annotations

import json
import math
import os
import re

PAGE_W = 595.0
PAGE_H = 842.0
HEADER_Y = 36.0
KEEP_TOP_Y = 52.0
FOOTER_Y = 792.0
PAGENO_Y = 808.0
BODY_Y = 110.0
STEP = 26.0
LINE_H = 14.0
MERGE = "merge"
TERMINALS = (chr(12290), chr(65294), ".", chr(65307), ";")
NEWLINE = chr(10)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "tests", "fixtures", "doc9"))


def line(text, y, height=LINE_H, x0=64.0, width=None):
    if width is None:
        width = max(120.0, min(470.0, 11.0 * len(text)))
    return {"text": text,
            "bbox": [round(x0, 2), round(y, 2),
                     round(x0 + width, 2), round(y + height, 2)]}


def shear_span(x0, y0, x1, y1, angle_deg):
    """Rotated scan: the box drifts in y across the page width."""
    if not angle_deg:
        return [x0, y0, x1, y1]
    slope = math.tan(math.radians(angle_deg))
    mid = (x0 + x1) / 2.0 - PAGE_W / 2.0
    dy = slope * mid
    return [x0, round(y0 + dy, 2), x1, round(y1 + dy, 2)]


def table_spec(y0, x0, col_widths, row_heights, texts, merges=()):
    xs = [x0]
    for w in col_widths:
        xs.append(xs[-1] + w)
    ys = [y0]
    for h in row_heights:
        ys.append(ys[-1] + h)
    cells = []
    covered = set()
    for row, col, row_span, col_span in merges:
        cells.append({"text": texts[row][col],
                      "bbox": [xs[col], ys[row], xs[col + col_span],
                               ys[row + row_span]]})
        for rr in range(row, row + row_span):
            for cc in range(col, col + col_span):
                covered.add((rr, cc))
    for rr, row in enumerate(texts):
        for cc, text in enumerate(row):
            if (rr, cc) in covered:
                continue
            cells.append({"text": text,
                          "bbox": [xs[cc], ys[rr], xs[cc + 1], ys[rr + 1]]})
    return {"bbox": [xs[0], ys[0], xs[-1], ys[-1]],
            "cells": cells,
            "_texts": texts,
            "_merges": list(merges)}


def expected_grid(texts, merges=()):
    rows = len(texts)
    cols = max(len(r) for r in texts)
    grid = [["" for _ in range(cols)] for _ in range(rows)]
    for rr, row in enumerate(texts):
        for cc, text in enumerate(row):
            grid[rr][cc] = text
    for row, col, row_span, col_span in merges:
        grid[row][col] = texts[row][col]
        for rr in range(row, row + row_span):
            for cc in range(col, col + col_span):
                if (rr, cc) != (row, col):
                    grid[rr][cc] = ""
    return grid
