"""Heuristic scan for user-visible English text that is NOT routed through the translation function (frontend/src).
Looks at JSX text nodes and placeholder/aria-label/title/alt attributes. Prints findings; exit code 0 (informational)."""
import re, pathlib
SKIP = {"Logo.tsx", "layout.tsx"}
found = {}
for f in sorted(pathlib.Path("frontend/src").rglob("*.tsx")):
    src = f.read_text(encoding="utf-8")
    items = [m.group(1).strip() for m in re.finditer(r">\s*([A-Za-z][A-Za-z ,.'’:()/-]{2,80}?)\s*<", src) if "{" not in m.group(1)]
    items += [m.group(2) for m in re.finditer(r'\b(placeholder|aria-label|title|alt)="([A-Za-z][^"{]{2,60})"', src)]
    items = [i for i in items if re.search(r"[a-z]{3}", i) and i not in ("FixForward",) and not re.fullmatch(r"[a-z_]+", i)]
    if items and f.name not in SKIP: found[str(f).replace("frontend/src/", "")] = items
total = sum(len(v) for v in found.values())
print(f"possible hard-coded visible strings: {total} in {len(found)} files")
for k, v in found.items(): print(f"  {k}: {v[:8]}")
