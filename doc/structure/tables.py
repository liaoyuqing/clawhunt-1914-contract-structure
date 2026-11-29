"""Table grid reconstruction (requirement rule 4).

Cells arrive as text + bbox from DOC-006/007 with no explicit row/column index.
The grid is rebuilt from the coordinates:

1. every cell contributes its left/right x edges, and its top/bottom y edges;
2. edges closer than `grid_tolerance` (2 pt) collapse into one grid line;
3. columns = x lines - 1, rows = y lines - 1;
4. a cell snaps to the nearest pair of grid lines on each axis, so a merged cell
   spans several columns/rows;
5. the text is written at the top-left corner of that span, and every other grid
   slot covered by the span is filled with the empty string (never None, never a
   duplicate of the text).

An irregular grid (one row with fewer cells) is padded with empty strings so that
every row of `cells` has the same length.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .models import BBox, OcrCell, OcrPage, OcrTable, StructureOptions, Table


@dataclass
class GridCell:
    text: str
    bbox: BBox
    row: int
    row_span: int
    col: int
    col_span: int


@dataclass
class TableGrid:
    page_no: int
    bbox: BBox
    x_lines: list = field(default_factory=list)
    y_lines: list = field(default_factory=list)
    rows: int = 0
    cols: int = 0
    cells: list = field(default_factory=list)
    merged: list = field(default_factory=list)
    overflow: list = field(default_factory=list)
    span_map: list = field(default_factory=list)


def _cluster_lines(values: list, tolerance: float) -> list:
    ordered = sorted(values)
    lines = []
    for value in ordered:
        if lines and value - lines[-1][-1] <= tolerance:
            lines[-1].append(value)
        else:
            lines.append([value])
    return [sum(group) / len(group) for group in lines]


def _nearest(lines: list, value: float) -> int:
    best = 0
    best_gap = abs(lines[0] - value)
    for idx in range(1, len(lines)):
        gap = abs(lines[idx] - value)
        if gap < best_gap:
            best = idx
            best_gap = gap
    return best


def build_grid(page_no: int, table: OcrTable,
               options: Optional[StructureOptions] = None) -> TableGrid:
    options = options or StructureOptions()
    cells = [c for c in table.cells if c.text.strip() or c.bbox.width > 0]
    if not cells:
        return TableGrid(page_no=page_no, bbox=table.bbox, rows=0, cols=0, cells=[])

    tolerance = options.grid_tolerance
    x_edges = []
    y_edges = []
    for cell in cells:
        x_edges.extend([cell.bbox.x0, cell.bbox.x1])
        y_edges.extend([cell.bbox.y0, cell.bbox.y1])
    x_lines = _cluster_lines(x_edges, tolerance)
    y_lines = _cluster_lines(y_edges, tolerance)

    if len(x_lines) < 2:
        x_lines = [min(c.bbox.x0 for c in cells), max(c.bbox.x1 for c in cells)]
    if len(y_lines) < 2:
        y_lines = [min(c.bbox.y0 for c in cells), max(c.bbox.y1 for c in cells)]

    cols = len(x_lines) - 1
    rows = len(y_lines) - 1

    grid = [[None for _ in range(cols)] for _ in range(rows)]
    spans = [[{"row_span": 1, "col_span": 1, "head": True} for _ in range(cols)]
             for _ in range(rows)]

    placed = []
    overflow = []
    for cell in sorted(cells, key=lambda c: (c.bbox.y0, c.bbox.x0)):
        c0 = _nearest(x_lines, cell.bbox.x0)
        c1 = _nearest(x_lines, cell.bbox.x1)
        r0 = _nearest(y_lines, cell.bbox.y0)
        r1 = _nearest(y_lines, cell.bbox.y1)
        if c1 <= c0:
            c1 = min(c0 + 1, cols)
        if r1 <= r0:
            r1 = min(r0 + 1, rows)
        c1 = min(c1, cols)
        r1 = min(r1, rows)
        row_span = r1 - r0
        col_span = c1 - c0
        if grid[r0][c0] is not None:
            # two cells claim the same anchor: the second one is a duplicate
            # reading of the same cell, keep the longer text and record it
            overflow.append({"at": [r0, c0], "text": cell.text})
            if len(cell.text) > len(grid[r0][c0]):
                grid[r0][c0] = cell.text
            continue
        grid[r0][c0] = cell.text
        spans[r0][c0] = {"row_span": row_span, "col_span": col_span, "head": True}
        for rr in range(r0, r1):
            for cc in range(c0, c1):
                if rr == r0 and cc == c0:
                    continue
                spans[rr][cc] = {"row_span": 1, "col_span": 1, "head": False}
                if grid[rr][cc] is None:
                    grid[rr][cc] = ""
        placed.append(GridCell(cell.text, cell.bbox, r0, row_span, c0, col_span))

    # unplaceable anchors are rare, but a row may still be entirely empty
    padded = []
    for row in grid:
        padded.append([("" if value is None else value) for value in row])

    merged = [{"row": c.row, "col": c.col, "row_span": c.row_span,
               "col_span": c.col_span, "text": c.text}
              for c in placed if c.row_span > 1 or c.col_span > 1]

    bbox = table.bbox
    return TableGrid(page_no=page_no, bbox=bbox, x_lines=x_lines, y_lines=y_lines,
                     rows=rows, cols=cols, cells=padded, merged=merged,
                     overflow=overflow, span_map=spans)


def build_tables(pages: list,
                 options: Optional[StructureOptions] = None) -> list:
    options = options or StructureOptions()
    out = []
    for page in pages:
        for table in page.tables:
            grid = build_grid(page.page_no, table, options)
            cells = grid.cells
            width = max([len(row) for row in cells], default=0)
            normalised = [row + [""] * (width - len(row)) for row in cells]
            out.append(Table(page_no=page.page_no, bbox=grid.bbox, cells=normalised))
    return out
