"""
Kotlin source parser for the code map (stdlib only, offline).

Produces exactly the same structure as scan.parse_file() does for Java, so everything after parsing
(classification, call linking, descriptions, the page) works the same for Java, Kotlin and mixed projects.

It is a fast text-based parser, not a compiler: types the code leaves to inference
(`val order = repo.load(id)`) are only known when they can be read from the text.
"""
import bisect
import json
import re

import scan as J  # shared helpers of the Java parser

KT_TYPE_RE = re.compile(
    r"(?<![\w.$@:])(?P<mods>(?:(?:data|enum|annotation|sealed|inner|value|open|abstract|private|internal|public|"
    r"protected|final|fun|expect|actual)\s+)*)(?P<kw>class|interface|object)\s+(?P<name>[A-Za-z_][\w]*)"
    r"|(?<![\w.$@:])companion\s+object\b(?:\s+(?P<cname>[A-Za-z_][\w]*))?")
KT_MODS = {"public", "private", "protected", "internal", "open", "final", "abstract", "override", "suspend", "inline",
           "operator", "infix", "tailrec", "external", "lateinit", "const", "data", "enum", "annotation", "sealed",
           "inner", "value", "expect", "actual", "companion", "vararg", "noinline", "crossinline", "reified"}
MEMBER_RE = re.compile(r"(?<![\w.$@:])(fun|val|var|constructor|init)\b")
FUN_RE = re.compile(r"fun\s+(?:<[^(){}]*?>\s*)?(?:(?P<recv>[\w.<>?, *]+?)\s*\.\s*)?(?P<name>[A-Za-z_][\w]*|`[^`]+`)\s*\(")
PROP_RE = re.compile(r"(?:val|var)\s+(?:<[^>]*>\s*)?(?:[\w.<>?]+\.)?(?P<name>[A-Za-z_][\w]*)\s*(?::\s*(?P<type>[^=\n{]+?))?\s*(?:=|by\b|\n|$|\{|;)")
LOCAL_DECL_RE = re.compile(r"\b(?:val|var)\s+([a-z_][\w]*)\s*:\s*([A-Z][\w.]*(?:<[^=\n]*?>)?)\??\s*(?==|\n|;|\))")
LOCAL_CTOR_RE = re.compile(r"\b(?:val|var)\s+([a-z_][\w]*)\s*=\s*([A-Z][\w]*)\s*[.(]")
USE_SITE_RE = re.compile(r"@(field|param|get|set|property|delegate|file|setparam|receiver):")
CALL_KEYWORDS = J.CALL_KEYWORDS | {"when", "fun", "object", "constructor", "init", "is", "in", "as", "by", "it"}


def norm_type(t):
    """Kotlin type -> the Java-style type string the rest of the scanner understands."""
    t = " ".join((t or "").split()).replace("?", "").strip()
    return re.sub(r"\s*=.*$", "", t)


def blank_use_sites(s):
    """'@field:Channel' -> '@      Channel' (same length) so annotation parsing sees 'Channel'."""
    return USE_SITE_RE.sub(lambda m: "@" + " " * (len(m.group(0)) - 1), s)


def ann_start(b, idx, floor):
    """Walk back from a declaration keyword over modifiers and annotations; return where they start."""
    i = idx
    while True:
        j = i - 1
        while j >= floor and b[j] in " \t\r\n":
            j -= 1
        if j < floor:
            return i
        if b[j] == ")":  # @Ann(...)?
            depth = 0
            k = j
            while k >= floor:
                if b[k] == ")":
                    depth += 1
                elif b[k] == "(":
                    depth -= 1
                    if depth == 0:
                        break
                k -= 1
            m = re.search(r"@\s*[\w.]+\s*$", b[floor:k])
            if not m:
                return i
            i = floor + m.start()
            continue
        if b[j].isalnum() or b[j] == "_":
            k = j
            while k >= floor and (b[k].isalnum() or b[k] in "_."):
                k -= 1
            word = b[k + 1:j + 1]
            at = k
            while at >= floor and b[at] in " \t":
                at -= 1
            if at >= floor and b[at] == "@":
                i = at
                continue
            if word in KT_MODS:
                i = k + 1
                continue
        return i


def header_end(b, i, n):
    """End of a class header that starts at i: index of its '{' (body) or of the char ending it."""
    depth = 0
    while i < n:
        ch = b[i]
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == "{":
            if depth <= 0:
                return i, True
            i = J.match_close(b, i)
        elif ch == "}" and depth <= 0:
            return i, False
        elif ch == ";" and depth <= 0:
            return i, False
        elif ch == "\n" and depth <= 0:
            before = b[:i].rstrip()
            after = b[i:].lstrip()
            if not (before.endswith((",", ":", "(", "<")) or after.startswith((":", "{", ",", "where ", "constructor"))
                    or re.match(r"@\w", after) and re.match(r"@[\w.]+(\([^)]*\))?\s*constructor\b", after)):
                return i, False
        i += 1
    return n, False


def split_params(ptext):
    out = []
    for p in J.split_top(ptext, angle=True):
        anns = [a.group(1).split(".")[-1] for a in J.ANN_RE.finditer(p) if a.group(1) != "interface"]
        q = " ".join(J.remove_annotations(p).split())
        prop = None
        mods = set()
        while True:
            m = re.match(r"^(\w+)\s+", q)
            if m and (m.group(1) in KT_MODS or m.group(1) in ("val", "var")):
                if m.group(1) in ("val", "var"):
                    prop = m.group(1)
                mods.add(m.group(1))
                q = q[m.end():]
                continue
            break
        m = re.match(r"^([A-Za-z_][\w]*)\s*:\s*(.+)$", q)
        if not m:
            continue
        typ = norm_type(m.group(2))
        if "vararg" in mods:
            typ += "[]"
        d = {"type": typ, "name": m.group(1)}
        if anns:
            d["anns"] = anns
        out.append((d, prop, anns, p))
    return out


def parse_kotlin_file(src, rel, opts):
    kept, blank, docs = J.strip_code(src)
    kept, blank = blank_use_sites(kept), blank_use_sites(blank)
    n = len(src)
    nl = [i for i, ch in enumerate(src) if ch == "\n"]
    line_of = lambda idx: bisect.bisect_right(nl, idx - 1) + 1  # noqa: E731
    pkg_m = re.search(r"^\s*package\s+([\w.]+)", blank, re.M)
    pkg = pkg_m.group(1) if pkg_m else ""
    imports = re.findall(r"^\s*import\s+([\w.]+(?:\.\*)?)", blank, re.M)

    # ---- type declarations
    types = []
    for m in KT_TYPE_RE.finditer(blank):
        if m.group("kw"):
            mods = m.group("mods").split()
            kw = m.group("kw")
            name = m.group("name")
            kind = "interface" if kw == "interface" else "object" if kw == "object" else \
                "enum" if "enum" in mods else "annotation" if "annotation" in mods else \
                "data class" if "data" in mods else "class"
            companion = False
        else:
            mods, kind, name, companion = [], "object", m.group("cname") or "Companion", True
        start_kw = m.start() if not m.group("kw") else m.start("kw") - len(m.group("mods"))
        hs = m.end()
        he, has_body = header_end(blank, hs, n)
        bs, be = (he, J.match_close(blank, he)) if has_body else (None, None)
        decl_start = ann_start(blank, start_kw, 0)
        types.append({"kind": kind, "name": name, "start": decl_start, "decl": start_kw, "hs": hs, "he": he,
                      "bs": bs, "be": be, "mods": mods, "companion": companion,
                      "anns": J.parse_annotations(kept[decl_start:start_kw], blank[decl_start:start_kw])})
    types.sort(key=lambda t: t["decl"])
    stack = []
    for t in types:
        while stack and not (stack[-1]["bs"] is not None and stack[-1]["bs"] < t["decl"] < stack[-1]["be"]):
            stack.pop()
        t["parent"] = stack[-1]["name_full"] if stack else None
        t["name_full"] = (stack[-1]["name_full"] + "." + t["name"]) if stack else t["name"]
        if t["bs"] is not None:
            stack.append(t)
    body_of = {t["bs"]: t["be"] for t in types if t["bs"] is not None}

    classes = []
    for t in types:
        header_b = blank[t["hs"]:t["he"]]
        header_k = kept[t["hs"]:t["he"]]
        ext, impls, ctor_params = None, [], []
        # primary constructor
        pm = re.match(r"\s*(?:<[^(){}]*>)?\s*((?:@[\w.]+(?:\([^)]*\))?\s*)*(?:\w+\s+)*constructor\s*)?\(", header_b)
        rest_from = 0
        if pm:
            p0 = pm.end() - 1
            p1 = J.match_close(header_b, p0)
            ctor_params = split_params(header_k[p0 + 1:p1])
            rest_from = p1 + 1
        sm = re.search(r":\s*(.+?)(?:\bwhere\b|$)", " ".join(J.remove_annotations(header_b[rest_from:]).split()))
        if sm:
            for sup in J.split_top(sm.group(1), angle=True):
                sup = re.sub(r"\s+by\s+.*$", "", sup).strip()
                is_class = "(" in sup
                base = sup.split("(")[0].strip()
                if not base:
                    continue
                if is_class and t["kind"] != "interface" and ext is None:
                    ext = base
                else:
                    impls.append(base)
        doc = ""
        for d0, d1, dt in docs:
            if d1 <= t["decl"] and not blank[d1:t["start"]].strip():
                doc = J.clean_doc(dt)
        cls = {"name": t["name_full"], "simple": t["name"], "kind": t["kind"], "pkg": pkg,
               "fqcn": (pkg + "." if pkg else "") + t["name_full"], "parent": t["parent"], "anns": t["anns"],
               "extends": ext, "implements": impls, "line": line_of(t["decl"]), "file": rel, "doc": doc,
               "fields": [], "methods": [], "imports": imports, "lang": "kotlin"}
        if t["companion"]:
            cls["companion"] = True
        for d, prop, anns, raw in ctor_params:
            if prop:
                fd = {"type": d["type"], "name": d["name"], "anns": anns}
                tgt = channel_target(raw)
                if tgt:
                    fd["target"] = tgt
                cls["fields"].append(fd)
        if t["bs"] is not None:
            parse_body(cls, t["bs"] + 1, t["be"], body_of, src, kept, blank, docs, line_of, opts,
                       skip_enum=t["kind"] == "enum")
        cls["hash"] = J.sha(header_b + "|" + json.dumps(cls["anns"]) + "|" +
                            "|".join(f["type"] + " " + f["name"] for f in cls["fields"]) + "|" +
                            "|".join(mm["hash"] for mm in cls["methods"]))
        classes.append(cls)

    # ---- top-level functions and properties -> a file class, like the Kotlin compiler does (OrderUtils.kt -> OrderUtilsKt)
    fname = rel.rsplit("/", 1)[-1][:-3]
    fcls = {"name": fname + "Kt", "simple": fname + "Kt", "kind": "file", "pkg": pkg,
            "fqcn": (pkg + "." if pkg else "") + fname + "Kt", "parent": None, "anns": [], "extends": None,
            "implements": [], "line": 1, "file": rel, "doc": "", "fields": [], "methods": [], "imports": imports,
            "lang": "kotlin"}
    top_bodies = dict(body_of)
    for t in types:  # also skip headers of top-level declarations (primary constructors etc.)
        top_bodies.setdefault(t["decl"], t["he"])
    parse_body(fcls, 0, n, top_bodies, src, kept, blank, docs, line_of, opts, top_level=types)
    if fcls["methods"]:
        fcls["hash"] = J.sha("|".join(mm["hash"] for mm in fcls["methods"]) + "|" +
                             "|".join(f["name"] for f in fcls["fields"]))
        classes.append(fcls)
    return {"pkg": pkg, "imports": imports, "classes": classes}


def channel_target(raw):
    m = re.search(r"@\s*(?:\w+\s*:\s*)?(?:Channel|RestClient)\s*\(\s*\"([^\"]*)\"", raw or "")
    return m.group(1) if m else None


def parse_body(cls, b0, b1, body_of, src, kept, blank, docs, line_of, opts, skip_enum=False, top_level=None):
    """Find member declarations at depth 0 of a class body (or of the file for top-level code)."""
    starts = []  # (keyword_pos, keyword)
    i = b0
    depth = 0
    if skip_enum:  # skip enum entries up to the first ';' at depth 0
        k = b0
        d = 0
        while k < b1:
            ch = blank[k]
            if ch in "({[":
                d += 1
            elif ch in ")}]":
                d -= 1
            elif ch == ";" and d == 0:
                i = k + 1
                break
            k += 1
        else:
            return
    tl_ranges = sorted((t["decl"], t["be"] if t["be"] is not None else t["he"]) for t in (top_level or []))
    while i < b1:
        if top_level is not None:
            jump = None
            for a, z in tl_ranges:
                if a <= i <= z:
                    jump = z
                    break
            if jump is not None:
                i = jump + 1
                continue
        ch = blank[i]
        if ch == "{" and i in body_of:  # nested type body
            i = body_of[i] + 1
            continue
        if ch in "({[":
            depth += 1
        elif ch in ")}]":
            depth -= 1
        elif depth == 0 and ch.isalpha():
            m = MEMBER_RE.match(blank, i)
            if m and (i == 0 or not (blank[i - 1].isalnum() or blank[i - 1] in "_$.@")):
                starts.append((i, m.group(1)))
                i = m.end()
                continue
            while i < b1 and (blank[i].isalnum() or blank[i] == "_"):
                i += 1
            continue
        i += 1
    # declaration regions: from annotation start to the start of the next declaration
    regions = []
    for idx, (pos, kw) in enumerate(starts):
        a0 = ann_start(blank, pos, b0)
        regions.append((a0, pos, kw))
    for idx, (a0, pos, kw) in enumerate(regions):
        limit = regions[idx + 1][0] if idx + 1 < len(regions) else b1
        if top_level is not None:  # don't run into the next top-level class
            for a, z in tl_ranges:
                if pos < a < limit:
                    limit = ann_start(blank, a, b0)
                    break
        if kw in ("fun", "constructor"):
            handle_fun(cls, a0, pos, kw, limit, src, kept, blank, docs, line_of, opts)
        elif kw in ("val", "var"):
            handle_prop(cls, a0, pos, limit, kept, blank)


def handle_prop(cls, a0, pos, limit, kept, blank):
    m = PROP_RE.match(blank, pos)
    if not m:
        return
    typ = norm_type(m.group("type")) if m.group("type") else ""
    if not typ:  # val log = LoggerFactory.getLogger(...) / val client = WebClient.create()
        # only a constructor call tells the type: 'val x = Foo(...)' (not 'Foo.create()')
        im = re.match(r"\s*=\s*([A-Z][\w]*)\s*\(", blank[m.end() - 1:limit]) or \
            re.match(r"\s*([A-Z][\w]*)\s*\(", blank[m.end():limit])
        typ = im.group(1) if im else ""
    anns = J.parse_annotations(kept[a0:pos], blank[a0:pos])
    if not typ:
        return
    fd = {"type": typ, "name": m.group("name"), "anns": [a[0] for a in anns]}
    tgt = channel_target(kept[a0:pos])
    if tgt:
        fd["target"] = tgt
    cls["fields"].append(fd)


def handle_fun(cls, a0, pos, kw, limit, src, kept, blank, docs, line_of, opts):
    if kw == "fun":
        m = FUN_RE.match(blank, pos)
        if not m:
            return
        name = m.group("name").strip("`")
        p0 = m.end() - 1
    else:
        m = re.match(r"constructor\s*\(", blank[pos:])
        if not m:
            return
        name = "<init>"
        p0 = pos + m.end() - 1
    p1 = J.match_close(blank, p0)
    params = [d for d, _, _, _ in split_params(kept[p0 + 1:p1])]
    # return type, then a block body, an expression body, or nothing (abstract)
    k = p1 + 1
    ret = ""
    rm = re.match(r"\s*:\s*([^={\n]+?)\s*(?=[={\n]|\bwhere\b|$)", blank[k:limit])
    if rm and kw == "fun":
        ret = norm_type(rm.group(1))
        k += rm.end()
    while k < limit and blank[k] in " \t\r\n":
        k += 1
    block = None
    if k < limit and blank[k] == "{":
        block = (k, J.match_close(blank, k))
        body_end = block[1]
        ret = ret or "Unit"
    elif k < limit and blank[k] == "=":
        e = limit - 1
        while e > k and blank[e] in " \t\r\n;":
            e -= 1
        block = (k, e)
        body_end = e
    else:
        body_end = p1
    anns = J.parse_annotations(kept[a0:pos], blank[a0:pos])
    mods = [w for w in J.remove_annotations(blank[a0:pos]).split() if w in KT_MODS]
    if not set(mods) & {"private", "protected", "internal"}:
        mods = ["public"] + mods
    doc = ""
    for d0, d1, dt in docs:
        if d1 <= a0 and not blank[d1:a0].strip() and d1 > a0 - 2000:
            doc = J.clean_doc(dt)
    hs = a0
    raw = src[hs:body_end + 1]
    meth = {"name": name, "ctor": kw == "constructor", "ret": ret, "params": params, "mods": mods, "anns": anns,
            "doc": doc, "line": line_of(hs), "endLine": line_of(body_end), "abstract": block is None,
            "hash": J.sha(" ".join(raw.split())), "calls": [], "locals": {}}
    if opts.get("snippets", True):
        lines = raw.splitlines()
        lim = opts.get("snippet_lines", 80)
        if lines:
            ind = min((len(l) - len(l.lstrip()) for l in lines[1:] if l.strip()), default=0)
            body = [lines[0]] + [l[ind:] if len(l) >= ind else l.lstrip() for l in lines[1:]]
            if len(body) > lim:
                body = body[:lim] + ["    // ... (%d more lines)" % (len(body) - lim)]
            meth["snippet"] = "\n".join(body)
    if block:
        c0, c1 = block
        # safe calls / not-null assertions behave like '.' for linking: 'repo?.find(' -> 'repo .find('
        bb = blank[c0:c1 + 1].replace("?.", " .").replace("!!.", "  .")
        bk = kept[c0:c1 + 1]
        loc = {}
        for lm in LOCAL_DECL_RE.finditer(bb):
            loc[lm.group(1)] = norm_type(lm.group(2))
        for lm in LOCAL_CTOR_RE.finditer(bb):
            loc.setdefault(lm.group(1), lm.group(2))
        for fm in re.finditer(r"\bfor\s*\(\s*([a-z_]\w*)\s*:\s*([A-Z][\w.]*)", bb):
            loc[fm.group(1)] = fm.group(2)
        meth["locals"] = loc
        calls = []

        def arity_and_lit(paren_idx):
            e = J.match_close(bb, paren_idx)
            inner = bb[paren_idx + 1:e]
            cnt = 0 if not inner.strip() else len(J.split_top(inner))
            if e + 1 < len(bb) and bb[e + 1:].lstrip().startswith("{"):
                cnt += 1  # trailing lambda argument
            lm2 = re.match(r'\s*"([^"$]*)"', bk[paren_idx + 1:e])
            return cnt, (lm2.group(1) if lm2 else None)

        for cm in J.RECV_RE.finditer(bb):
            a, lit = arity_and_lit(cm.end() - 1)
            calls.append({"r": cm.group(1), "m": cm.group(2), "a": a, "l": line_of(c0 + cm.start()), "s": lit})
        for cm in J.BARE_RE.finditer(bb):
            nm = cm.group(1)
            if nm in CALL_KEYWORDS:
                continue
            if re.search(r"\bfun\s+$", bb[max(0, cm.start() - 6):cm.start()]):
                continue
            a, lit = arity_and_lit(cm.end() - 1)
            calls.append({"r": None, "m": nm, "a": a, "l": line_of(c0 + cm.start()), "s": lit})
        for cm in J.REF_RE.finditer(bb):
            if cm.group(2) in ("new", "class"):
                continue
            calls.append({"r": cm.group(1), "m": cm.group(2), "a": -1, "l": line_of(c0 + cm.start()), "s": None})
        calls.sort(key=lambda c: c["l"])
        meth["calls"] = calls
    cls["methods"].append(meth)
