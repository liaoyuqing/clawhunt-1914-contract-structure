import re
p = r"E:\AI接单\Clawhunt\delivery\solutions\AsterCode\1914-v1.md"
t = open(p, encoding="utf-8").read()
print("chars", len(t))
for b in ["localhost","127.0.0.1","0.0.0.0","raw.githubusercontent","占位","placeholder","TODO","xxxx","lorem ipsum"]:
    if b.lower() in t.lower(): print("HIT", b)
print("ipv4", re.findall(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", t))
print("sha40", re.findall(r"\b[0-9a-f]{40}\b", t, re.I))
print("213 remaining:", t.count("213"))
