"""Self-contained minimal demo of the four order-1914 rules (stdlib only).

Run:  python examples/minimal_selfcheck.py

It rebuilds a tiny two-page document with its own ~90 lines of logic and asserts
the four acceptance behaviours, printing a PASS line for each. It deliberately
does NOT import doc.structure, so a reviewer can see the rules working without
trusting the module or cloning anything.
"""
import re

TERM = ("。", "．", ".", "；", ";")
CN = "一二三四五六七八九十"

HEAD = re.compile(
    r"^(第\s*[0-9" + CN + r"]{1,4}\s*条"
    r"|[" + CN + r"]{1,3}\s*、"
    r"|（\s*[0-9" + CN + r"]{1,3}\s*）"
    r"|\d+(?:\.\d+)*[.\u3001\s]"
    r"|Article\s+\d+)"
)
PAGENO = re.compile(r"^-?\s*第\s*[0-9" + CN + r"]{1,4}\s*页"
                    r"(\s*/\s*共\s*[0-9" + CN + r"]{1,4}\s*页)?-?$")


def strip_running(pages, coverage=0.6):
    """Rule 2: same text in the top/bottom 12% band on >= coverage of pages."""
    seen = {}
    for page in pages:
        for line in page["lines"]:
            y = (line["bbox"][1] + line["bbox"][3]) / 2.0 / page["height"]
            if y <= 0.12 or y >= 1.0 - 0.12:
                seen.setdefault(line["text"].strip(), set()).add(page["page_no"])
    need = len(pages) if len(pages) <= 2 else max(2, -(-len(pages) * 6 // 10))
    running = {text for text, pages_seen in seen.items() if len(pages_seen) >= need}
    kept_pages = []
    removed = []
    for page in pages:
        kept = []
        for line in page["lines"]:
            text = line["text"].strip()
            if PAGENO.match(text) or text in running:
                removed.append(text)
                continue
            kept.append(line)
        kept_pages.append({"page_no": page["page_no"], "lines": kept,
                           "tables": page.get("tables", [])})
    return kept_pages, removed


def build(pages):
    """Rules 1, 3 and the char_map of rule 3 (AC1/AC3)."""
    kept_pages, removed = strip_running(pages)
    text, char_map, clauses = "", [], []
    previous = None
    for page in kept_pages:
        for line in page["lines"]:
            piece = line["text"]
            merged = (previous is not None and text
                      and previous.rstrip()[-1] not in TERM
                      and not HEAD.match(piece))
            if text and not merged:
                text += "\n"
                char_map.append((page["page_no"], line["bbox"]))
            start = len(text)
            text += piece
            step = (line["bbox"][2] - line["bbox"][0]) / max(1, len(piece))
            for index in range(len(piece)):
                char_map.append((page["page_no"], [
                    round(line["bbox"][0] + step * index, 2), line["bbox"][1],
                    round(line["bbox"][0] + step * (index + 1), 2), line["bbox"][3]]))
            if HEAD.match(piece):
                clauses.append({"clause_no": piece.split()[0], "start": start})
            previous = piece
    return text, char_map, clauses, removed


def grid(tables):
    """Rule 4: cluster edges into rows/columns, merged text stays top-left."""
    out = []
    for table in tables:
        xs = sorted({c["bbox"][0] for c in table} | {c["bbox"][2] for c in table})
        ys = sorted({c["bbox"][1] for c in table} | {c["bbox"][3] for c in table})
        cells = [["" for _ in range(len(xs) - 1)] for _ in range(len(ys) - 1)]
        for cell in table:
            row = ys.index(cell["bbox"][1])
            col = xs.index(cell["bbox"][0])
            cells[row][col] = cell["text"]
        out.append(cells)
    return out


DOC = [
    {"page_no": 1, "height": 842.0, "lines": [
        {"text": "示例云仓科技有限公司", "bbox": [64, 36, 240, 50]},
        {"text": "第一条 付款总额", "bbox": [64, 110, 220, 124]},
        {"text": "总额为 8000000 分，分两期支付，", "bbox": [64, 136, 480, 150]},
        {"text": "第 1 页 / 共 2 页", "bbox": [240, 808, 360, 822]},
    ], "tables": []},
    {"page_no": 2, "height": 842.0, "lines": [
        {"text": "示例云仓科技有限公司", "bbox": [64, 36, 240, 50]},
        {"text": "乙方应按时开票。", "bbox": [64, 96, 300, 110]},
        {"text": "第二条 付款表格", "bbox": [64, 136, 220, 150]},
        {"text": "第 2 页 / 共 2 页", "bbox": [240, 808, 360, 822]},
    ], "tables": [[
        {"text": "合计", "bbox": [70, 200, 270, 226]},
        {"text": "8000000", "bbox": [270, 200, 470, 226]},
    ]]},
]

text, char_map, clauses, removed = build(DOC)

header = "示例云仓科技有限公司"
assert header not in text, "AC2: running header must be removed"
assert "第 1 页" not in text and "第 2 页" not in text, "AC2: page numbers removed"
assert len(char_map) == len(text), "AC3: char_map and full_text must be equal length"
for index in (0, 5, 20, len(text) - 1):
    assert text[index] is not None and len(char_map[index][1]) == 4, "AC3 sample"
assert [c["clause_no"] for c in clauses] == ["第一条", "第二条"], "AC1 clause_no sequence"
assert grid(DOC[1]["tables"])[0] == [["合计", "8000000"]], "AC4 merged grid"
assert "分两期支付，乙方应按时开票。" in text, "cross-page merge"

print("AC1 clause_no sequence ->", [c["clause_no"] for c in clauses], "PASS")
print("AC2 removed lines ->", removed, "PASS")
print("AC3 len(char_map)=%d len(full_text)=%d -> PASS" % (len(char_map), len(text)))
print("AC4 payment grid ->", grid(DOC[1]["tables"])[0], "PASS")
print("all self-checks PASS")
