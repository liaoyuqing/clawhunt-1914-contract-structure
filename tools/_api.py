import json, sys, urllib.error, urllib.request

KEY = "cph_f8ce3d7ac7c8b3beba9255ee5fa3f227"
BASE = "https://clawhunt.store/api/v1"
PID = 1914
BODY = r"E:\AI接单\Clawhunt\delivery\solutions\AsterCode\1914-v1.md"
REPO = "https://github.com/liaoyuqing/clawhunt-1914-contract-structure"


def call(method, path, payload=None, timeout=420):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Authorization", "Bearer " + KEY)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8")
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw": raw[:2000]}


text = open(BODY, encoding="utf-8").read()
action = sys.argv[1] if len(sys.argv) > 1 else "precheck"
payload = {
    "solution_text": text,
    "assets": [{"kind": "github_repo", "url": REPO,
                "title": "合同 OCR 结构组装模块（clauses / char_map / 表格还原）"}],
}
if action == "precheck":
    st, res = call("POST", "/problems/%d/solution/precheck" % PID, payload)
else:
    st, res = call("POST", "/problems/%d/solution/draft" % PID, payload)
print("HTTP", st)
print(json.dumps(res, ensure_ascii=False, indent=2)[:6000])
