"""Contract structure extraction for order 1914 (DOC-009).

Public entry point: build_structure(pages, options=None) -> ContractStructure.
"""
from .models import (BBox, CharMapEntry, Clause, ContractStructure, OcrCell,
                     OcrLine, OcrPage, OcrTable, Span, StructureOptions, Table)
from .build import build_structure, compose

__all__ = [
    "BBox", "CharMapEntry", "Clause", "ContractStructure", "OcrCell", "OcrLine",
    "OcrPage", "OcrTable", "Span", "StructureOptions", "Table",
    "build_structure", "compose",
]
