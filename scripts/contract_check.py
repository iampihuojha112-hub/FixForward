"""Static API contract check between the Next.js frontend and the FastAPI backend.
 1. every frontend api()/useApi() call must match a backend route (method + path);
 2. JSON body keys sent by the frontend must exist in the backend request schema, and required keys must be present;
 3. lists backend routes that no frontend code calls.
Run from the project root: python scripts/contract_check.py   (needs backend deps). Exit code 1 on any mismatch (1 and 2)."""
import re, sys, pathlib
sys.path.insert(0, "backend")
from app.main import app

SPEC = app.openapi()
norm = lambda p: re.sub(r"\{[^}/]+\}", "{x}", re.sub(r"\$\{[^}]*\}", "{x}", p)).split("?")[0].rstrip("/")
backend = {}
for path, ops in SPEC["paths"].items():
    for m, op in ops.items():
        body = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
        if body and "$ref" in body:
            body = SPEC["components"]["schemas"][body["$ref"].split("/")[-1]]
        backend[(m.upper(), norm(path))] = body

def match_brace(s, i):
    d = 0
    for j in range(i, len(s)):
        d += (s[j] == "{") - (s[j] == "}")
        if d == 0: return j
    return len(s) - 1

def top_keys(obj):
    """Keys of a JS object literal: split on top-level commas; `a: v` -> a, shorthand `a` -> a, `...x` -> '...'."""
    inner, parts, d, cur = obj[1:-1], [], 0, ""
    for ch in inner:
        if ch in "{[(": d += 1
        elif ch in "}])": d -= 1
        if ch == "," and d == 0: parts.append(cur); cur = ""
        else: cur += ch
    parts.append(cur)
    keys = []
    for seg in parts:
        seg = seg.strip()
        if not seg: continue
        if seg.startswith("..."): keys.append("..."); continue
        m = re.match(r"""["']?(\w+)["']?\s*(?::|$)""", seg)
        if m: keys.append(m.group(1))
    return keys

def read_template(src, j):
    """src[j] == '`'. Returns (text, end_index) honouring nested ${ ... `...` ... }."""
    i, depth = j + 1, 0
    while i < len(src):
        if src.startswith("${", i): depth += 1; i += 2; continue
        if src[i] == "}" and depth: depth -= 1
        elif src[i] == "`" and depth == 0: return src[j + 1:i], i + 1
        elif src[i] == "`" and depth: i = read_template(src, i)[1]; continue
        i += 1
    return src[j + 1:], len(src)

def variants(path):
    m = re.search(r'\$\{[^{}`]*\?\s*"([^"]*)"\s*:\s*"([^"]*)"\}', path)
    if not m: return [path]
    return [v for alt in (m.group(1), m.group(2)) for v in variants(path[:m.start()] + alt + path[m.end():])]

calls = []
for f in pathlib.Path("frontend/src").rglob("*.ts*"):
    src = f.read_text(encoding="utf-8")
    consts = dict(re.findall(r"const (\w+) = `(/api[^`]*)`", src))
    def sub(p):
        for _ in range(3):
            for k, v in consts.items(): p = p.replace("${" + k + "}", v)
        return p
    for m in re.finditer(r"\b(api|useApi)(?:<[^>]*>)?\(\s*", src):
        j = m.end(); first = src[j:j + 1]
        if first == "`":
            path, rest_start = read_template(src, j)
        elif first in "\"'":
            e = src.index(first, j + 1); path = src[j + 1:e]; rest_start = e + 1
        else:
            ident = re.match(r"(\w+)", src[j:]); path = consts.get(ident.group(1)) if ident else None; rest_start = j + (len(ident.group(1)) if ident else 0)
            if not path:
                tern = re.match(r"\w+\s*\?\s*`([^`]*)`", src[j:])
                if tern: path, rest_start = tern.group(1), j + tern.end()
        if not path or not sub(path).startswith("/api"): continue
        path = sub(path); depth, k = 0, rest_start
        # ?optional query strings with nested templates are dropped
        path = re.sub(r"\$\{[^{}]*`[^`]*`[^{}]*\}", "", path)
        while k < len(src):                      # find end of the call
            depth += (src[k] in "([{") - (src[k] in ")]}")
            if depth < 0: break
            k += 1
        rest = src[rest_start:k]
        meth = (re.search(r'method:\s*"(\w+)"', rest) or [None, "GET"])[1]
        jm = re.search(r"json:\s*(\{)", rest); keys = None
        if jm: s0 = jm.start(1); keys = top_keys(rest[s0:match_brace(rest, s0) + 1])
        for v in variants(path): calls.append((str(f), meth, norm(v), keys))

bad_route = sorted({(f, m, p) for f, m, p, _ in calls if (m, p) not in backend})
bad_body = []
for f, m, p, keys in calls:
    sch = backend.get((m, p))
    if keys is None or not sch: continue
    props, req = set(sch.get("properties", {})), set(sch.get("required", []))
    if not props: continue                       # free-form dict body
    unknown = [k for k in keys if k not in props and k != "..."]
    missing = [] if "..." in keys else [k for k in req if k not in keys]
    if unknown or missing: bad_body.append((f, m, p, unknown, missing))
used = {(m, p) for _, m, p, _ in calls}
unused = sorted(b for b in backend if b not in used and not b[1].startswith("/api/health"))
print(f"frontend calls: {len(calls)} | backend routes: {len(backend)} | bodies checked: {sum(1 for c in calls if c[3] is not None)}")
print("ROUTE MISMATCHES:", *(f"\n  {m} {p} ({f})" for f, m, p in bad_route) or ["none"])
print("BODY MISMATCHES:", *(f"\n  {m} {p} ({f}) unknown={u} missing={mi}" for f, m, p, u, mi in bad_body) or ["none"])
print("BACKEND ROUTES NOT CALLED BY ANY FRONTEND CODE:", *(f"\n  {m} {p}" for m, p in unused) or ["none"])
sys.exit(1 if bad_route or bad_body else 0)
