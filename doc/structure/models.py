"""Data models for order 1914: contract structure extraction.

Input mirrors the OcrPage structure delivered by DOC-006 / DOC-007: page size,
recognised text lines with bounding boxes, and optional explicit table blocks.
Output is the ContractStructure consumed by the field-extraction stage.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence


@dataclass(frozen=True)
class BBox:
    """Axis aligned box in page coordinates: left, top, right, bottom."""

    x0: float
    y0: float
    x1: float
    y1: float

    def __post_init__(self) -> None:
        if self.x1 < self.x0 or self.y1 < self.y0:
            raise ValueError("invalid bbox %r" % (self.as_list(),))

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def center_x(self) -> float:
        return (self.x0 + self.x1) / 2.0

    @property
    def center_y(self) -> float:
        return (self.y0 + self.y1) / 2.0

    def as_list(self) -> list:
        return [self.x0, self.y0, self.x1, self.y1]

    def as_tuple(self) -> tuple:
        return (self.x0, self.y0, self.x1, self.y1)

    def contains(self, x: float, y: float) -> bool:
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1

    def vertical_overlap(self, other: "BBox") -> float:
        top = max(self.y0, other.y0)
        bottom = min(self.y1, other.y1)
        return max(0.0, bottom - top)

    def union(self, other: "BBox") -> "BBox":
        return BBox(min(self.x0, other.x0), min(self.y0, other.y0),
                    max(self.x1, other.x1), max(self.y1, other.y1))

    def rounded(self, digits: int = 2) -> "BBox":
        return BBox(round(self.x0, digits), round(self.y0, digits),
                    round(self.x1, digits), round(self.y1, digits))

    @classmethod
    def from_any(cls, value: Any) -> "BBox":
        if isinstance(value, BBox):
            return value
        if isinstance(value, Mapping):
            return cls(float(value["x0"]), float(value["y0"]),
                       float(value["x1"]), float(value["y1"]))
        seq = list(value)
        if len(seq) != 4:
            raise ValueError("bbox needs 4 numbers, got %r" % (value,))
        return cls(float(seq[0]), float(seq[1]), float(seq[2]), float(seq[3]))


@dataclass
class OcrChar:
    """Optional glyph-level box, when the OCR stage provides one per character."""

    text: str
    bbox: BBox

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "OcrChar":
        if "bbox" not in data:
            raise ValueError("char entry needs bbox: %r" % (data,))
        return cls(str(data.get("text", "")), BBox.from_any(data["bbox"]))


@dataclass
class OcrLine:
    text: str
    bbox: BBox
    chars: list = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "OcrLine":
        if "bbox" not in data:
            raise ValueError("line entry needs bbox: %r" % (data,))
        text = str(data.get("text", ""))
        chars = [OcrChar.from_dict(c) for c in data.get("chars") or []]
        return cls(text, BBox.from_any(data["bbox"]), chars)

    def glyph_boxes(self) -> Optional[list]:
        """Glyph boxes aligned with the text when the OCR stage supplied them."""
        if len(self.chars) != len(self.text) or not self.chars:
            return None
        if "".join(c.text for c in self.chars) != self.text:
            return None
        return [c.bbox for c in self.chars]


@dataclass
class OcrCell:
    text: str
    bbox: BBox

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "OcrCell":
        return cls(str(data.get("text", "")), BBox.from_any(data["bbox"]))


@dataclass
class OcrTable:
    bbox: BBox
    cells: list = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "OcrTable":
        cells = [OcrCell.from_dict(c) for c in data.get("cells", [])]
        if data.get("bbox") is not None:
            bbox = BBox.from_any(data["bbox"])
        elif cells:
            bbox = cells[0].bbox
            for cell in cells[1:]:
                bbox = bbox.union(cell.bbox)
        else:
            raise ValueError("table needs bbox or cells")
        return cls(bbox=bbox, cells=cells)


@dataclass
class OcrPage:
    page_no: int
    width: float
    height: float
    lines: list = field(default_factory=list)
    tables: list = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Any) -> "OcrPage":
        """Parse one OCR page. Malformed input raises ValueError with the field name."""
        if not isinstance(data, Mapping):
            raise ValueError("page must be an object, got %s" % type(data).__name__)
        if "page_no" not in data:
            raise ValueError("page entry needs page_no")
        width = data.get("width", data.get("page_width"))
        height = data.get("height", data.get("page_height"))
        if width is None or height is None:
            raise ValueError("page %r needs width and height" % (data.get("page_no"),))
        if float(width) <= 0 or float(height) <= 0:
            raise ValueError("page %r needs a positive width and height"
                             % (data.get("page_no"),))
        raw_lines = data.get("lines") or []
        raw_tables = data.get("tables") or []
        if not isinstance(raw_lines, list):
            raise ValueError("page %r lines must be a list"
                             % (data.get("page_no"),))
        if not isinstance(raw_tables, list):
            raise ValueError("page %r tables must be a list"
                             % (data.get("page_no"),))
        return cls(
            page_no=int(data["page_no"]),
            width=float(width),
            height=float(height),
            lines=[OcrLine.from_dict(x) for x in raw_lines],
            tables=[OcrTable.from_dict(x) for x in raw_tables],
        )


@dataclass(frozen=True)
class StructureOptions:
    """Thresholds of the structure builder, all documented in README."""

    coverage: float = 0.6
    band_ratio: float = 0.12
    position_tolerance: float = 0.02
    grid_tolerance: float = 2.0
    column_gap: float = 18.0
    row_gap: float = 12.0
    space_between_ascii_on_merge: bool = True


@dataclass
class Span:
    """One kept source line placed inside full_text."""

    line: OcrLine
    page_no: int
    line_index: int
    start: int
    end: int
    merged_from_previous: bool = False


@dataclass(frozen=True)
class CharMapEntry:
    page_no: int
    bbox: BBox

    def as_list(self) -> list:
        return [self.page_no, self.bbox.as_list()]


@dataclass
class Clause:
    clause_no: str
    heading: str
    text: str
    char_start: int
    char_end: int
    page_from: int
    page_to: int
    has_body: bool = True

    def as_dict(self) -> dict:
        return {
            "clause_no": self.clause_no,
            "heading": self.heading,
            "text": self.text,
            "char_start": self.char_start,
            "char_end": self.char_end,
            "page_from": self.page_from,
            "page_to": self.page_to,
            "has_body": self.has_body,
        }


@dataclass
class Table:
    page_no: int
    bbox: BBox
    cells: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"page_no": self.page_no, "bbox": self.bbox.as_list(),
                "cells": [list(row) for row in self.cells]}


@dataclass
class ContractStructure:
    full_text: str
    char_map: list = field(default_factory=list)
    clauses: list = field(default_factory=list)
    tables: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "full_text": self.full_text,
            "char_map": [entry.as_list() for entry in self.char_map],
            "clauses": [c.as_dict() for c in self.clauses],
            "tables": [t.as_dict() for t in self.tables],
        }
