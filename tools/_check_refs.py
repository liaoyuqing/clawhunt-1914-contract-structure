import re, subprocess
p = r"E:\AI接单\Clawhunt\delivery\solutions\AsterCode\1914-v1.md"
t = open(p, encoding="utf-8").read()
ROOT = r"E:\AI接单\Clawhunt\delivery\work\1914"
files = set(subprocess.run(["git", "ls-tree", "-r", "HEAD", "--name-only"], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8").stdout.splitlines())
refs = sorted(set(m.group(1) for m in re.finditer(r"`([A-Za-z0-9_./-]+.(?:py|log|json|md|ini))`", t)))
missing = [r for r in refs if r not in files and not r.startswith("*")]
print("refs", len(refs))
for r in refs:
    print(("OK  " if r in files else "MISS"), r)
