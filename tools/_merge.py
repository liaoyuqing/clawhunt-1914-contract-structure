import io, os
base = r"E:\AI接单\Clawhunt\delivery\work\1914\tools\parts"
out = r"E:\AI接单\Clawhunt\delivery\work\1914\tools\make_fixtures.py"
chunks = []
for name in ["a.py", "b.py", "c.py", "d.py", "e.py", "f.py"]:
    with open(os.path.join(base, name), encoding="utf-8") as fh:
        chunks.append(fh.read())
text = "".join(chunks)
with open(out, "w", encoding="utf-8", newline="\n") as fh:
    fh.write(text)
import ast
ast.parse(text)
print("merged", len(text))
