import json, os, sys
sys.path.insert(0, r"E:\AI接单\Clawhunt\delivery\work\1914")
from doc.structure import OcrPage, build_structure
FIX = r"E:\AI接单\Clawhunt\delivery\work\1914\tests\fixtures\doc9"
fid = "contract-01-article"
pages = [OcrPage.from_dict(p) for p in json.load(open(os.path.join(FIX, fid + ".pages.json"), encoding="utf-8"))["pages"]]
exp = json.load(open(os.path.join(FIX, fid + ".expected.json"), encoding="utf-8"))
st = build_structure(pages)
# compare with uniform estimate
from doc.structure.models import BBox
def uniform(line, i, n):
    step = line.bbox.width / n
    return [round(line.bbox.x0 + step*i, 2), line.bbox.y0, round(line.bbox.x0 + step*(i+1), 2), line.bbox.y1]
# find first line carrying chars
line = None
for pg in pages:
    for ln in pg.lines:
        if ln.chars:
            line = ln; break
    if line: break
print("sample line:", line.text)
print("glyph[0]:", line.chars[0].bbox.as_list(), "uniform[0]:", uniform(line, 0, len(line.text)))
print("glyph[1]:", line.chars[1].bbox.as_list(), "uniform[1]:", uniform(line, 1, len(line.text)))
diff = sum(1 for s in exp["char_samples"]
           if [round(v,2) for v in s["bbox"]] !=
              [round(v,2) for v in (st.char_map[s["index"]].bbox.as_list())])
print("mismatches vs impl:", diff)
