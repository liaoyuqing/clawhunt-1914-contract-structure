"""Assembly of full_text, char_map, clauses and tables (order 1914).

Pipeline
  1. collect table regions per page; a line whose centre is inside a table region
     is re-materialised through tables[] only (README: table text is not in
     full_text) and can never open a clause or vote on a running header;
  2. remove running headers/footers and page-number lines (headers.py);
  3. lay the kept lines out page by page, joining a page break only when the
     cross-page merge rule holds;
  4. produce full_text and char_map in the same loop, so every character has
     exactly one (page_no, bbox) entry and len(char_map) == len(full_text);
  5. cut clause headings out of full_text so that
     clause.text == full_text[char_start:char_end] holds by construction;
  6. rebuild table grids from cell coordinates (tables.py).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Sequence

from .headers import strip_header_footer
from .models import (BBox, CharMapEntry, Clause, ContractStructure, OcrLine,
                     Span, StructureOptions)
from .numbering import detect_number
from .tables import build_tables

NEWLINE = chr(10)

# Requirement rule 3 names exactly two terminators: a full stop and a semicolon
# (both the ideographic and the ASCII spelling). A line ending with one of them
# never merges with the next page.
TERMINAL_PUNCTUATION = frozenset({chr(12290), chr(65294), ".", chr(65307), ";"})
# chr(12290) = full stop, chr(65294) = ideographic full stop,
# chr(65307) = ideographic semicolon.

# Guard against joining a display line or a stamp to body text.
MERGE_HEIGHT_FACTOR = 2.5


def _is_terminal(line: OcrLine) -> bool:
    stripped = line.text.rstrip()
    return bool(stripped) and stripped[-1] in TERMINAL_PUNCTUATION


def _heights_compatible(prev: OcrLine, nxt: OcrLine) -> bool:
    a, b = prev.bbox.height, nxt.bbox.height
    if a <= 0 or b <= 0:
        return True
    return max(a, b) / min(a, b) <= MERGE_HEIGHT_FACTOR


def _join_separator(prev: OcrLine, nxt: OcrLine) -> str:
    """Empty for CJK; one space when two ASCII alphanumeric runs would collide."""
    left = prev.text.rstrip()
    right = nxt.text.lstrip()
    if not left or not right:
        return ""
    if left[-1].isascii() and left[-1].isalnum() and right[0].isascii() and right[0].isalnum():
        return " "
    return ""


def should_merge_across_pages(prev: Optional[OcrLine], nxt: Optional[OcrLine]) -> bool:
    """Rule 3: the previous page last line does not end with a full stop or a
    semicolon, and the next page first line does not open a clause."""
    if prev is None or nxt is None:
        return False
    if not prev.text.strip() or not nxt.text.strip():
        return False
    if _is_terminal(prev):
        return False
    if detect_number(nxt.text) is not None:
        return False
    return _heights_compatible(prev, nxt)


@dataclass
class Layout:
    text: str = ""
    char_map: list = field(default_factory=list)
    spans: list = field(default_factory=list)


def char_bbox(line: OcrLine, index: int, count: int) -> BBox:
    """Box of one character.

    When the OCR stage supplied a full list of glyph boxes for the line they are
    used verbatim (exact mapping). Otherwise the line box is split uniformly and
    the result is a declared estimate (README, known limitation).
    """
    if count <= 0:
        return line.bbox
    glyphs = line.glyph_boxes()
    if glyphs is not None:
        return glyphs[index]
    step = line.bbox.width / count
    return BBox(line.bbox.x0 + step * index, line.bbox.y0,
                line.bbox.x0 + step * (index + 1), line.bbox.y1)


def compose(pages: list, options: Optional[StructureOptions] = None,
            removed_keys: Optional[set] = None,
            table_keys: Optional[set] = None) -> Layout:
    """Lay out every kept line, producing full_text and its char_map."""
    options = options or StructureOptions()
    removed_keys = removed_keys or set()
    table_keys = table_keys or set()
    layout = Layout(char_map=[], spans=[])
    parts = []
    offset = 0
    prev_line = None
    prev_page = None

    for page in pages:
        first_kept = True
        for idx, line in enumerate(page.lines):
            if (page.page_no, idx) in removed_keys:
                continue
            if (page.page_no, idx) in table_keys:
                continue
            if not line.text.strip():
                continue
            merged = False
            if first_kept and prev_line is not None and should_merge_across_pages(prev_line, line):
                merged = True
                separator = _join_separator(prev_line, line)
                if separator:
                    parts.append(separator)
                    # a join separator belongs to the box of the line it opens
                    layout.char_map.append(CharMapEntry(page.page_no, line.bbox))
                    offset += len(separator)
            if not merged and parts:
                parts.append(NEWLINE)
                # the line break belongs to the box of the line it precedes
                layout.char_map.append(CharMapEntry(page.page_no, line.bbox))
                offset += 1

            text = line.text
            start = offset
            for pos in range(len(text)):
                layout.char_map.append(
                    CharMapEntry(page.page_no, char_bbox(line, pos, len(text))))
            parts.append(text)
            offset += len(text)
            layout.spans.append(Span(line=line, page_no=page.page_no,
                                     line_index=idx, start=start, end=offset,
                                     merged_from_previous=merged))
            prev_line = line
            prev_page = page.page_no
            first_kept = False

    layout.text = "".join(parts)
    return layout


def table_boxes(pages: list) -> dict:
    boxes = {}
    for page in pages:
        if page.tables:
            boxes[page.page_no] = [t.bbox for t in page.tables]
    return boxes


def table_line_keys(pages: list) -> set:
    boxes = table_boxes(pages)
    keys = set()
    for page in pages:
        for idx, line in enumerate(page.lines):
            for box in boxes.get(page.page_no, []):
                if box.contains(line.bbox.center_x, line.bbox.center_y):
                    keys.add((page.page_no, idx))
                    break
    return keys


def clause_slices(layout: Layout, table_keys: set) -> list:
    """Cut the composed text at every clause heading line."""
    items = []
    current = None
    current_top = None
    for span in layout.spans:
        if (span.page_no, span.line_index) in table_keys:
            continue
        match = detect_number(span.line.text, current_top)
        if match is None:
            # a body line extends the open clause; a heading would shorten it
            if current is not None:
                current["last"] = span
                current["page_to"] = span.page_no
            continue
        if current is not None:
            items.append(current)
        if match.level == 1 and match.clause_no.isdigit():
            current_top = int(match.clause_no)
        current = {
            "clause_no": match.clause_no,
            "char_start": span.start,
            "page_from": span.page_no,
            "page_to": span.page_no,
            "first": span,
            "last": span,
            "family": match.family,
        }
    if current is not None:
        items.append(current)

    out = []
    for item in items:
        start = item["char_start"]
        end = item["last"].end
        raw = layout.text[start:end]
        chunks = raw.split(NEWLINE)
        heading = chunks[0].strip() if chunks else ""
        body = NEWLINE.join(chunks[1:]).strip()
        out.append(Clause(clause_no=item["clause_no"], heading=heading,
                          text=body, char_start=start, char_end=end,
                          page_from=item["page_from"], page_to=item["page_to"],
                          has_body=bool(body)))
    return out


def build_structure(pages: Sequence,
                    options: Optional[StructureOptions] = None) -> ContractStructure:
    """Build the contract structure from per-page OCR results. Pure function."""
    options = options or StructureOptions()
    pages = list(pages)
    if not pages:
        return ContractStructure(full_text="", char_map=[], clauses=[], tables=[])
    for page in pages:
        if not hasattr(page, "lines") or not hasattr(page, "page_no"):
            raise TypeError("build_structure expects OcrPage objects, got %r"
                            % (type(page).__name__,))
        if float(page.height) <= 0:
            raise ValueError("page %r has a non-positive height"
                             % (page.page_no,))

    boxes = table_boxes(pages)
    hf = strip_header_footer(pages, options, exclude_pages=boxes)
    removed = {(p, i) for p, i, _reason in hf.removed}
    keys = table_line_keys(pages)
    layout = compose(pages, options, removed_keys=removed, table_keys=keys)
    clauses = clause_slices(layout, keys)
    tables = build_tables(pages, options)
    structure = ContractStructure(full_text=layout.text,
                                 char_map=layout.char_map,
                                 clauses=clauses, tables=tables)
    line_index = {(page.page_no, idx): line.text
                  for page in pages for idx, line in enumerate(page.lines)}
    structure.removed_lines = [(p, i, r, line_index.get((p, i), ""))
                               for p, i, r in hf.removed]
    structure.clusters = hf.clusters
    structure.spans = layout.spans
    return structure
