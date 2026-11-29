import json, os, sys
sys.path.insert(0, r"E:\AI接单\Clawhunt\delivery\work\1914")
from doc.structure import OcrPage, build_structure
FIX = r"E:\AI接单\Clawhunt\delivery\work\1914\tests\fixtures\doc9"
idx = json.load(open(os.path.join(FIX, "index.json"), encoding="utf-8"))["fixtures"]
for it in idx:
    fid = it["id"]
    pages = [OcrPage.from_dict(p) for p in json.load(open(os.path.join(FIX, fid + ".pages.json"), encoding="utf-8"))["pages"]]
    st = build_structure(pages)
    kinds = {}
    for p, i, r, t in st.removed_lines:
        kinds[r] = kinds.get(r, 0) + 1
    print(fid, "removed", len(st.removed_lines), kinds)
    print("   clusters:", [(c["text"], c["band"], len(c["pages"]), c["coverage"]) for c in st.clusters])
    print("   first char:", repr(st.full_text[0]), st.char_map[0].page_no, [round(v,2) for v in st.char_map[0].bbox.as_list()])
    print("   last char:", repr(st.full_text[-1]), st.char_map[-1].page_no)
