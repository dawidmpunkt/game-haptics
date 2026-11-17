#!/usr/bin/env python3
"""S1: static catalog of WWHD sound (SE) and rumble call sites -> SQLite.

Usage: build_catalog.py <decomp wwhd_src dir> [out.sqlite]
Input: ZeldaWWHDDecomp/wwhd source (CC0). Regex only, no compiler.
Own approach (not taken from elsewhere).
"""
import re, sqlite3, sys
from pathlib import Path

SRC = Path(sys.argv[1])
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).with_name("catalog.sqlite")
EXT = (".cpp", ".h", ".c")

ENUM_RE = re.compile(r"\b(JA_SE_[A-Z0-9_]+)\s*=\s*(0x[0-9A-Fa-f]+|\d+)")
SE_CALL_RE = re.compile(
    r"\b(mDoAud_se(?:Start\w*|DeleteObject\w*|Stop\w*|aEnvSePlay|aShoreSE\w*)"
    r"|(?<![\w_])se(?:Start(?:Level|MapInfo|SwordCut|System)?|DeleteObject))\s*\(")
VIB_CALL_RE = re.compile(r"\b(StartShock|StartQuakeCustom|StartQuake)\s*\(")
PATT_RE = re.compile(r"static const vib_pattern (\w\w)_patt\[\d+\]\s*=\s*\{(.*?)\};", re.S)
FUNC_RE = re.compile(r"^[\w:<>\*&\s,]+?\b([\w:~]+)\s*\([^;{]*\)\s*(?:const\s*)?\{?\s*$")


def files():
    for p in sorted(SRC.rglob("*")):
        if p.suffix in EXT and p.is_file():
            yield p


def args_at(text, start):
    """Split call args starting right after '('. Returns list or None."""
    depth, cur, out = 1, [], []
    for ch in text[start:start + 400]:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                out.append("".join(cur).strip())
                return out
        if ch == "," and depth == 1:
            out.append("".join(cur).strip()); cur = []
        else:
            cur.append(ch)
    return None


def resolve(expr, names):
    e = re.sub(r"^\(?\s*(?:u32|s32|int)\s*\)\s*", "", expr or "").strip()
    e = re.sub(r"^(?:\w+::)+(?=JA_SE_)", "", e)          # Link07::JA_SE_x -> JA_SE_x
    e = re.sub(r"(?<=[0-9A-Fa-f])[uU]$", "", e)           # 0x123u -> 0x123
    if re.fullmatch(r"0x[0-9A-Fa-f]+|\d+", e):
        return int(e, 0)
    if e.startswith("-") and re.fullmatch(r"-(0x[0-9A-Fa-f]+|\d+)", e):
        return -int(e[1:], 0)
    return names.get(e)


def func_index(lines):
    """Line number -> nearest preceding function-looking definition (heuristic)."""
    cur, out = None, []
    for ln in lines:
        if ln and not ln[0].isspace() and not ln.startswith(("#", "//", "/*", "}")):
            m = FUNC_RE.match(ln)
            if m and m.group(1) not in ("if", "for", "while", "switch", "return"):
                cur = m.group(1)
        out.append(cur)
    return out


def main():
    db = sqlite3.connect(OUT.with_suffix(".tmp"))
    db.executescript(Path(__file__).with_name("schema.sql").read_text())
    texts = {p: p.read_text(errors="replace") for p in files()}

    # se: enum names
    names, se = {}, {}
    for p, t in texts.items():
        for name, val in ENUM_RE.findall(t):
            v = int(val, 0)
            names.setdefault(name, v)
            if v in se:
                if name != se[v][0] and name not in se[v][2]:
                    se[v][2].append(name)
            else:
                se[v] = [name, str(p.relative_to(SRC)), []]
    for v, (name, hdr, al) in se.items():
        grp = name[len("JA_SE_"):].split("_")[0]
        db.execute("INSERT INTO se VALUES (?,?,?,?,?)", (v, name, ",".join(al) or None, grp, hdr))

    # vib_pattern
    vib_t = texts.get(SRC / "d" / "d_vibration.cpp", "")
    for tbl, body in PATT_RE.findall(vib_t):
        for i, (r, l, m) in enumerate(re.findall(r"\{\s*(\w+),\s*(\w+),\s*(0x[0-9A-Fa-f]+)\s*\}", body)):
            db.execute("INSERT INTO vib_pattern VALUES (?,?,?,?,?)", (tbl, i, int(r, 0), int(l, 0), m))

    # call sites
    for p, t in texts.items():
        if p.suffix == ".h":
            continue  # declarations/inline wrappers, not game call sites
        rel = str(p.relative_to(SRC))
        actor = p.name if p.name.startswith("d_a_") else None
        lines = t.split("\n")
        fidx = func_index(lines)
        starts = [0]
        for ln in lines:
            starts.append(starts[-1] + len(ln) + 1)
        import bisect
        def lineno(pos):
            return bisect.bisect_right(starts, pos)
        for regex, kind in ((SE_CALL_RE, "se"), (VIB_CALL_RE, "vib")):
            for m in regex.finditer(t):
                lno = lineno(m.start())
                src_line = lines[lno - 1].lstrip()
                if src_line.startswith(("//", "/*", "*")):
                    continue
                pre = t[max(0, m.start() - 40):m.start()]
                if re.search(r"(?:u8|u32|BOOL|void|int|s32)\s+(?:\w+::)?$", pre):
                    continue  # a definition/declaration, not a call
                a = args_at(t, m.end())
                if a is None:
                    continue
                func = fidx[lno - 1]
                if kind == "se":
                    expr = a[0] if a else ""
                    db.execute("INSERT INTO se_callsite VALUES (?,?,?,?,?,?,?)",
                               (rel, lno, func, m.group(1), expr, resolve(expr, names), actor))
                else:
                    call = m.group(1)
                    if call == "StartQuakeCustom":
                        a = a[1:]  # drop custom pattern pointer -> (flags..)
                        a = [None] + a
                    if len(a) == 4:
                        a = a[1:]  # gabi-style: (vib, pattern, flags, coord)
                    a = (a + [None, None, None])[:3]
                    db.execute("INSERT INTO vib_callsite VALUES (?,?,?,?,?,?,?,?,?,?)",
                               (rel, lno, func, call, a[0], a[1], a[2],
                                resolve(a[0], {}), resolve(a[1], {}), actor))
    db.commit(); db.close()
    OUT.with_suffix(".tmp").replace(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
