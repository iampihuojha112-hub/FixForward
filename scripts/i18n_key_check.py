"""Every translation key used in frontend code must exist in messages/en.json (and so, by the parity test, in hi and kn).
Handles t("a.b"), t(`a.${x}`) (prefix only), and useTranslations("ns") + t("k"). Run from the project root."""
import json, re, pathlib, sys
en = json.load(open("frontend/messages/en.json", encoding="utf-8"))
def has_prefix(prefix):
    parent, _, stem = prefix.rpartition(".")
    cur = en
    for p in [x for x in parent.split(".") if x]:
        cur = cur.get(p, {}) if isinstance(cur, dict) else {}
    return isinstance(cur, dict) and any(k.startswith(stem) for k in cur)


def has(key):
    cur = en
    for p in key.split("."):
        if not isinstance(cur, dict) or p not in cur: return False
        cur = cur[p]
    return True
bad, n = [], 0
for f in pathlib.Path("frontend/src").rglob("*.ts*"):
    src = f.read_text(encoding="utf-8")
    ns = {m.group(1): m.group(2) for m in re.finditer(r'const (\w+) = useTranslations\((?:"(\w+)")?\)', src)}
    for m in re.finditer(r'\b(t|ts|tu)\(\s*([`"\'])([^`"\']+)\2', src):
        var, key = m.group(1), m.group(3)
        prefix = ns.get(var) or ""
        if "${" in key:
            base = key.split("${")[0]
            full = f"{prefix}.{base}".strip(".") if prefix else base
            ok = has_prefix(full) if full else True
        else:
            full = f"{prefix}.{key}".strip(".") if prefix else key
            ok = has(full)
        n += 1
        if not ok: bad.append((str(f), full))
print(f"translation lookups checked: {n}")
print("MISSING KEYS:", *(f"\n  {k}  ({f})" for f, k in sorted(set(bad))) or ["none"])
sys.exit(1 if bad else 0)
