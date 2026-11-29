import json, os, sys
sys.path.insert(0, r"E:\AI接单\Clawhunt\delivery\work\1914")
from doc.structure import OcrPage, build_structure
FIX = r"E:\AI接单\Clawhunt\delivery\work\1914\tests\fixtures\doc9"
idx = json.load(open(os.path.join(FIX, "index.json"), encoding="utf-8"))["fixtures"]
for it in idx:
    fid = it["id"]
    pages = [OcrPage.from_dict(p) for p in json.load(open(os.path.join(FIX, fid + ".pages.json"), encoding="utf-8"))["pages"]]
    st = build_structure(pages)
    print(fid, "pages", len(pages), "clauses", len(st.clauses), "chars", len(st.full_text), "tables", len(st.tables))
    for t in st.tables:
        print("   table page", t.page_no, "rows", len(t.cells), "cols", len(t.cells[0]), "cells", t.cells)
print()
# merged detail for contract-05
pages = [OcrPage.from_dict(p) for p in json.load(open(os.path.join(FIX, "contract-05-payment-table.pages.json"), encoding="utf-8"))["pages"]]
st = build_structure(pages)
for c in st.clauses:
    print(c.clause_no, "|", c.heading[:24], "| p", c.page_from, "-", c.page_to, "|", c.char_start, c.char_end)
