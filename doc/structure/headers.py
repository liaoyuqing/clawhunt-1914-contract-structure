"""Header / footer removal (requirement rule 2).

A line is treated as a running header or footer when the same normalised text
appears at the same vertical position on at least `coverage` (60%) of the pages.
Same position is measured on the y-centre normalised by page height with a
tolerance of `position_tolerance` (2% of the page height). Only the top `band`
(12%) and the bottom `band` (12%) of a page may host a running header/footer,
which keeps a repeated contract title that sits in the middle of a body page.

Page-number lines (第 X 页 / 共 Y 页, - X -, Page X of Y) are removed separately,
because a scanner often prints them on only some pages of the document.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from .models import OcrLine, OcrPage, StructureOptions

# Chinese numerals allowed inside a page-number label.
CN = "0-9一二三四五六七八九十百零〇"

RE_PAGE_LABEL = re.compile(r"^[-—–\s]*第\s*[0-9一二三四五六七八九十百零〇]{1,4}\s*页[-—–\s]*$")
RE_PAGE_LABEL_TOTAL = re.compile(
    r"^[-—–\s]*第\s*[0-9一二三四五六七八九十百零〇]{1,4}\s*页\s*[/／]\s*"
    r"共\s*[0-9一二三四五六七八九十百零〇]{1,4}\s*页[-—–\s]*$"
)
RE_PAGE_OF = re.compile(
    r"^[-—–\s]*Page\s+[0-9]{1,4}\s+(?:of|/)\s+[0-9]{1,4}[-—–\s]*$",
    re.IGNORECASE,
)
RE_PAGE_BARE = re.compile(r"^[-—–\s]*[0-9]{1,4}[-—–\s]*$")
RE_PAGE_DASH = re.compile(r"^[-—–]\s*[0-9]{1,4}\s*[-—–]$")
RE_PAGE_HINT = re.compile(
    r"(?:共\s*[0-9一二三四五六七八九十百零〇]{1,4}\s*页|of\s+[0-9]{1,4})",
    re.IGNORECASE,
)


def is_page_number_line(text: str) -> bool:
    """True for the page-number family; false for bare numerals such as a clause no."""
    stripped = text.strip()
    if not stripped:
        return False
    if RE_PAGE_LABEL_TOTAL.match(stripped):
        return True
    if RE_PAGE_LABEL.match(stripped):
        return True
    if RE_PAGE_OF.match(stripped):
        return True
    if RE_PAGE_DASH.match(stripped):
        return True
    if RE_PAGE_HINT.search(stripped) and RE_PAGE_BARE.match(stripped.replace(" ", "")):
        return True
    return False


def normalise_text(text: str) -> str:
    """Lower-case, drop whitespace and digit runs so a changing page number still clusters."""
    lowered = text.strip().lower()
    no_digits = re.sub(r"[0-9]+", "#", lowered)
    no_digits = re.sub(r"[一二三四五六七八九十百零〇]+(?=页)", "#", no_digits)
    return re.sub(r"\s+", "", no_digits)


@dataclass
class HeaderFooterResult:
    removed: list = field(default_factory=list)
    kept: list = field(default_factory=list)
    header_footer_texts: list = field(default_factory=list)
    page_number_texts: list = field(default_factory=list)
    clusters: list = field(default_factory=list)


def _y_ratio(line: OcrLine, page: OcrPage) -> float:
    return line.bbox.center_y / page.height if page.height else 0.0


def _band(line: OcrLine, page: OcrPage, band: float) -> Optional[str]:
    ratio = _y_ratio(line, page)
    if ratio <= band:
        return "top"
    if ratio >= 1.0 - band:
        return "bottom"
    return None


def strip_header_footer(pages: list, options: Optional[StructureOptions] = None,
                        exclude_pages: Optional[dict] = None) -> HeaderFooterResult:
    """Classify every line of every page as kept or removed.

    exclude_pages maps page_no -> list of bboxes (table regions); a line whose
    centre lies inside such a bbox never votes on whether a running header exists.
    """
    options = options or StructureOptions()
    exclude_pages = exclude_pages or {}
    total = len(pages)
    result = HeaderFooterResult()

    if total == 0:
        return result

    groups = {}
    for page in pages:
        excluded = exclude_pages.get(page.page_no, [])
        for idx, line in enumerate(page.lines):
            if not line.text.strip():
                continue
            if is_page_number_line(line.text):
                result.removed.append((page.page_no, idx, "page_number"))
                result.page_number_texts.append(line.text)
                continue
            if any(box.contains(line.bbox.center_x, line.bbox.center_y) for box in excluded):
                continue
            band = _band(line, page, options.band_ratio)
            if band is None:
                continue
            key = (normalise_text(line.text), band)
            groups.setdefault(key, []).append((page.page_no, idx, _y_ratio(line, page)))

    min_pages = _required_pages(total, options.coverage)
    running = set()
    for (norm, band), hits in groups.items():
        page_set = {h[0] for h in hits}
        if len(page_set) < min_pages:
            continue
        for cluster in _cluster_by_y(hits, options.position_tolerance):
            cluster_pages = {h[0] for h in cluster}
            if len(cluster_pages) < min_pages:
                continue
            result.clusters.append({
                "text": norm,
                "band": band,
                "pages": sorted(cluster_pages),
                "coverage": round(len(cluster_pages) / total, 4),
                "y_ratio": round(sum(h[2] for h in cluster) / len(cluster), 4),
            })
            result.header_footer_texts.append(norm)
            for page_no, idx, _y in cluster:
                if (page_no, idx) in running:
                    continue
                running.add((page_no, idx))
                result.removed.append((page_no, idx, "header_footer"))

    removed_keys = {(p, i) for p, i, _r in result.removed}
    for page in pages:
        for idx, _line in enumerate(page.lines):
            if (page.page_no, idx) not in removed_keys:
                result.kept.append((page.page_no, idx))

    result.removed.sort()
    return result


def _required_pages(total: int, coverage: float) -> int:
    """Pages a cluster must span. Small documents use appears-on-every-page."""
    if total <= 2:
        return total
    needed = int(-(-total * coverage // 1))
    return max(2, needed)


def _cluster_by_y(hits: list, tolerance: float) -> list:
    ordered = sorted(hits, key=lambda h: h[2])
    clusters = []
    for hit in ordered:
        if clusters and hit[2] - clusters[-1][0][2] <= tolerance:
            clusters[-1].append(hit)
        else:
            clusters.append([hit])
    return clusters
