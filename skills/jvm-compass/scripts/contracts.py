#!/usr/bin/env python3
"""
JVM Compass code map - service contracts (OpenAPI / Swagger), stdlib only, offline.

Projects often define their APIs in OpenAPI files and let a generator write the Java interfaces
(controllers then only "implement XxxApi") and the REST clients. The URLs, verbs and the API
designers' descriptions live in those contracts, not in the hand-written code. This script finds,
records and reads them. scan.py uses the result to give controller methods their endpoints and to
show calls through generated clients as calls to outside systems.

Where the contracts are is recorded in <project>/.project-map/config.json (the team may commit it):

  {"contracts": [
     {"path": "backend/src/main/service-contracts"},                       # file, folder or glob
     {"maven": "com.acme:api-contracts:${contracts.version}",               # from the local Maven repo
      "spec": "contracts/orders/v1/*.yaml"},                                # optional glob inside the jar
     {"jar": "libs/partner-api.jar", "spec": "*.yaml"}
   ]}

"contracts": [] means "this project has none" (so the skill does not ask again).
Maven versions may use ${property} from the project's pom.xml files. Only local files are read;
nothing is downloaded.

Commands:
  status   <root>                     what is recorded, and whether each source can be read
  discover <root>                     candidates: spec files in the repo, hints in pom.xml, local jars
  add      <root> (--path P | --maven G:A:V[:CLASSIFIER] | --jar J) [--spec GLOB]
  none     <root>                     record that the project has no contracts
  list     <root>                     operations read from the recorded contracts
"""
import argparse
import fnmatch
import glob
import json
import os
import re
import sys
import zipfile

if sys.version_info < (3, 8):  # keep this check before anything that needs a newer Python
    sys.exit("ERROR: the code map needs Python 3.8 or newer, this is Python %d.%d. "
             "Run scripts/check_python.py for how to fix it." % sys.version_info[:2])

OUT_DIR = ".project-map"
VERBS = ("get", "put", "post", "delete", "patch", "head", "options", "trace")
SPEC_EXT = (".yaml", ".yml", ".json")
NOT_CONTRACT_GROUPS = ("org.apache.", "org.openapitools", "io.swagger", "org.springdoc", "org.springframework",
                       "jakarta.", "javax.", "com.fasterxml", "org.eclipse.", "io.quarkus", "io.smallrye")
WALK_SKIP = {".git", "node_modules", ".project-map", ".idea", ".gradle", ".vscode", "classes", "test-classes"}

# ----------------------------------------------------------------- minimal YAML reader


def _scalar(v):
    v = v.strip()
    if not v:
        return None
    if v[0] in "\"'":
        q = v[0]
        end = v.rfind(q)
        s = v[1:end] if end > 0 else v[1:]
        if q == "'":
            return s.replace("''", "'")
        esc = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "/": "/", " ": " ", "r": ""}
        return re.sub(r'\\(.)', lambda m: esc.get(m.group(1), m.group(1)), s)
    if v.startswith("[") and v.endswith("]"):
        return [_scalar(x) for x in _split_flow(v[1:-1]) if x.strip()]
    if v.startswith("{") and v.endswith("}"):
        out = {}
        for part in _split_flow(v[1:-1]):
            if ":" in part:
                k, _, val = part.partition(":")
                out[_scalar(k)] = _scalar(val)
        return out
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("null", "~"):
        return None
    if re.match(r"^-?\d+$", v):
        return int(v)
    return v


def _split_flow(s):
    parts, depth, cur, q = [], 0, [], None
    for ch in s:
        if q:
            cur.append(ch)
            if ch == q:
                q = None
            continue
        if ch in "\"'":
            q = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    parts.append("".join(cur))
    return parts


def _strip_comment(line):
    q = None
    for i, ch in enumerate(line):
        if q:
            if ch == q:
                q = None
        elif ch in "\"'":
            if i == 0 or line[i - 1] in " :-[{,":
                q = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i].rstrip()
    return line.rstrip()


def yaml_load(text):
    """Small YAML reader for OpenAPI files: block mappings and sequences, plain/quoted scalars,
    block scalars (| and >), simple flow collections. Anchors, tags and multi-documents are not
    supported (OpenAPI files rarely use them). Uses PyYAML instead when it is installed."""
    try:
        import yaml  # optional
        return yaml.safe_load(text)
    except ImportError:
        pass
    except Exception:  # noqa: BLE001 - fall back to the small reader on odd input
        pass
    lines = text.replace("\t", "    ").splitlines()
    pos = [0]

    def indent_of(s):
        return len(s) - len(s.lstrip(" "))

    def next_content():
        while pos[0] < len(lines):
            raw = lines[pos[0]]
            st = _strip_comment(raw)
            if st.strip() and not st.strip().startswith(("---", "...")) or (st.strip() and len(st.strip()) > 3):
                if st.strip() in ("---", "..."):
                    pos[0] += 1
                    continue
                return st
            pos[0] += 1
        return None

    def block_scalar(style, parent_indent):
        out = []
        ind = None
        while pos[0] < len(lines):
            raw = lines[pos[0]]
            if raw.strip() == "":
                out.append("")
                pos[0] += 1
                continue
            i = indent_of(raw)
            if i <= parent_indent:
                break
            if ind is None:
                ind = i
            out.append(raw[ind:] if i >= ind else raw.strip())
            pos[0] += 1
        while out and out[-1] == "":
            out.pop()
        if style.startswith(">"):
            txt, para = [], []
            for ln in out:
                if ln == "":
                    txt.append(" ".join(para))
                    para = []
                else:
                    para.append(ln.strip())
            txt.append(" ".join(para))
            return "\n".join(t for t in txt).strip()
        return "\n".join(out)

    def value_after(rest, cur_indent):
        rest = rest.strip()
        if rest.startswith(("|", ">")):
            pos[0] += 1
            return block_scalar(rest, cur_indent)
        if rest == "":
            pos[0] += 1
            nxt = next_content()
            if nxt is None:
                return None
            ni = indent_of(nxt)
            if ni > cur_indent or (ni == cur_indent and nxt.lstrip().startswith("- ")):
                return parse_block(ni)
            return None
        # plain multi-line scalar continuation
        val = rest
        pos[0] += 1
        if val[0] not in "\"'[{":
            while pos[0] < len(lines):
                raw = _strip_comment(lines[pos[0]])
                if not raw.strip() or indent_of(raw) <= cur_indent or re.match(r"^\s*(- |[^\s:]+:(\s|$))", raw):
                    break
                val += " " + raw.strip()
                pos[0] += 1
        elif val[0] in "\"'" and (len(val) == 1 or not val.rstrip().endswith(val[0])):
            while pos[0] < len(lines):  # quoted scalar over several lines (a line break folds to a space)
                raw = lines[pos[0]]
                pos[0] += 1
                if val.endswith("\\") and rest[0] == '"':
                    val = val[:-1] + raw.strip()  # escaped line break: join without a space
                else:
                    val += " " + raw.strip()
                if raw.rstrip().endswith(rest[0]):
                    break
        return _scalar(val)

    def split_key(s):
        m = re.match(r"^(\"[^\"]*\"|'[^']*'|[^\s:][^:]*?)\s*:(\s+|$)(.*)$", s)
        if not m:
            return None, None
        return _scalar(m.group(1)), m.group(3)

    def parse_block(ind):
        first = next_content()
        if first is None:
            return None
        if first.lstrip().startswith("- ") or first.strip() == "-":
            seq = []
            while True:
                ln = next_content()
                if ln is None or indent_of(ln) != ind or not (ln.lstrip().startswith("- ") or ln.strip() == "-"):
                    break
                item = ln.lstrip()[1:].lstrip()
                item_ind = ind + (len(ln.lstrip()) - len(item))
                k, rest = split_key(item) if item else (None, None)
                if k is not None and not item.startswith(("\"", "'")) or (k is not None and item[0] in "\"'" and ":" in item):
                    lines[pos[0]] = " " * item_ind + item  # re-read the item as a mapping
                    seq.append(parse_block(item_ind))
                elif item == "":
                    seq.append(value_after("", ind))
                else:
                    seq.append(value_after(item, ind))
            return seq
        mp = {}
        while True:
            ln = next_content()
            if ln is None or indent_of(ln) != ind or ln.lstrip().startswith("- "):
                if ln is not None and indent_of(ln) > ind:
                    pos[0] += 1  # stray deeper line: skip
                    continue
                break
            k, rest = split_key(ln.strip())
            if k is None:
                pos[0] += 1
                continue
            mp[k] = value_after(rest, ind)
        return mp

    first = next_content()
    if first is None:
        return None
    return parse_block(indent_of(first))


def load_spec_text(text, name=""):
    t = text.lstrip()
    if t.startswith("{"):
        try:
            return json.loads(text)
        except ValueError:
            return None
    try:
        return yaml_load(text)
    except Exception:  # noqa: BLE001
        return None


def looks_like_spec(head):
    return bool(re.search(r"^\s*[\"']?(openapi|swagger)[\"']?\s*:", head, re.M))

# ----------------------------------------------------------------- config + maven


def config_path(root):
    return os.path.join(root, OUT_DIR, "config.json")


def load_config(root):
    p = config_path(root)
    if os.path.isfile(p):
        try:
            return json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            sys.exit("Could not read %s (invalid JSON?). Fix or delete it." % p)
    return {}


def save_config(root, cfg):
    os.makedirs(os.path.join(root, OUT_DIR), exist_ok=True)
    with open(config_path(root), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")


def maven_repo(cfg):
    if cfg.get("mavenRepo"):
        return os.path.expanduser(cfg["mavenRepo"])
    home = os.path.expanduser("~")
    for st in (os.path.join(home, ".m2", "settings.xml"),):
        if os.path.isfile(st):
            try:
                m = re.search(r"<localRepository>\s*([^<]+?)\s*</localRepository>", open(st, encoding="utf-8").read())
                if m:
                    return os.path.expanduser(m.group(1).replace("${user.home}", home))
            except OSError:
                pass
    return os.path.join(home, ".m2", "repository")


def pom_files(root):
    out = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in WALK_SKIP and d != "target" and not d.startswith(".")]
        if "pom.xml" in fns:
            out.append(os.path.join(dp, "pom.xml"))
    return out


def pom_properties(root):
    props = {}
    for p in pom_files(root):
        try:
            txt = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        txt = re.sub(r"<!--.*?-->", "", txt, flags=re.S)
        for block in re.findall(r"<properties>(.*?)</properties>", txt, re.S):
            for k, v in re.findall(r"<([\w.\-]+)>\s*([^<]*?)\s*</\1>", block):
                props.setdefault(k, v)
        m = re.search(r"<artifactId>[^<]*</artifactId>\s*<version>([^<]+)</version>", txt)
        if m and p == os.path.join(root, "pom.xml"):
            props.setdefault("project.version", m.group(1).strip())
    return props


def resolve_props(s, props):
    for _ in range(5):
        new = re.sub(r"\$\{([^}]+)\}", lambda m: props.get(m.group(1), m.group(0)), s)
        if new == s:
            break
        s = new
    return s


def maven_jars(coord, cfg, props):
    """'group:artifact:version[:classifier]' -> (list of jar paths, problem or None)."""
    parts = resolve_props(coord, props).split(":")
    if len(parts) < 3:
        return [], "Maven coordinate must be group:artifact:version[:classifier]: " + coord
    g, a, v = parts[0], parts[1], parts[2]
    cl = parts[3] if len(parts) > 3 else None
    if "${" in v:
        return [], "version %s is not defined in the project's pom.xml properties" % v
    d = os.path.join(maven_repo(cfg), *g.split("."), a)
    if v.upper() == "LATEST":
        vs = sorted(x for x in os.listdir(d) if os.path.isdir(os.path.join(d, x))) if os.path.isdir(d) else []
        if not vs:
            return [], "no versions of %s:%s in the local Maven repository (%s)" % (g, a, d)
        v = vs[-1]
    vd = os.path.join(d, v)
    if not os.path.isdir(vd):
        return [], ("%s:%s:%s is not in the local Maven repository (%s). Build the project once "
                    "(mvn generate-sources) so Maven downloads it." % (g, a, v, vd))
    jars = sorted(glob.glob(os.path.join(vd, "*.jar")))
    if cl:
        jars = [j for j in jars if j.endswith("-%s.jar" % cl)]
    else:
        jars = [j for j in jars if not j.endswith(("-sources.jar", "-javadoc.jar", "-tests.jar"))] or jars
    if not jars:
        return [], "no jar%s in %s" % (" with classifier " + cl if cl else "", vd)
    return jars, None

# ----------------------------------------------------------------- reading sources


def iter_source_specs(root, src, cfg, props):
    """Yield (label, name, text) for every spec file of one config entry; problems as (label, None, msg)."""
    label = src.get("path") or src.get("maven") or src.get("jar") or "?"
    spec_glob = src.get("spec")
    if src.get("path"):
        p = src["path"]
        base = p if os.path.isabs(p) else os.path.join(root, p)
        if os.path.isdir(base):
            files = []
            for dp, dns, fns in os.walk(base):
                dns[:] = [d for d in dns if d not in WALK_SKIP]
                files += [os.path.join(dp, f) for f in fns if f.endswith(SPEC_EXT)]
        else:
            files = [f for f in glob.glob(base, recursive=True) if os.path.isfile(f)]
        if not files:
            yield label, None, "nothing found at " + base
        for f in sorted(files):
            rel = os.path.relpath(f, root).replace(os.sep, "/")
            if spec_glob and not fnmatch.fnmatch(rel, spec_glob) and not fnmatch.fnmatch(os.path.basename(f), spec_glob):
                continue
            try:
                txt = open(f, encoding="utf-8", errors="replace").read()
            except OSError as e:
                yield label, None, str(e)
                continue
            if looks_like_spec(txt[:4000]) or txt.lstrip().startswith("{") and '"openapi"' in txt[:4000]:
                yield label, rel, txt
        return
    if src.get("maven"):
        jars, problem = maven_jars(src["maven"], cfg, props)
        if problem:
            yield label, None, problem
            return
    else:
        j = src["jar"]
        j = j if os.path.isabs(j) else os.path.join(root, j)
        if not os.path.isfile(j):
            yield label, None, "jar not found: " + j
            return
        jars = [j]
    found = False
    for j in jars:
        try:
            z = zipfile.ZipFile(j)
        except (OSError, zipfile.BadZipFile) as e:
            yield label, None, "cannot open %s: %s" % (j, e)
            continue
        for n in z.namelist():
            if not n.endswith(SPEC_EXT) or (spec_glob and not fnmatch.fnmatch(n, spec_glob)):
                continue
            txt = z.read(n).decode("utf-8", "replace")
            if looks_like_spec(txt[:4000]):
                found = True
                yield label, os.path.basename(j) + "!/" + n, txt
        if found:
            break  # first jar (e.g. the main one before a classifier variant) that has specs
    if not found:
        yield label, None, "no OpenAPI files%s in %s" % (" matching " + spec_glob if spec_glob else "", ", ".join(jars))


def camel(s, upper=True):
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", s or "") if p]
    out = "".join(p[:1].upper() + p[1:] for p in parts)
    return out if upper else out[:1].lower() + out[1:]


def derived_method(path, verb):
    """Name openapi-generator gives an operation without operationId: '/employees/{id}/photo' GET -> employeesIdPhotoGet."""
    return camel(re.sub(r"[{}]", "", path), upper=False) + verb[:1].upper() + verb[1:]


def api_class_name(tag):
    """openapi-generator naming: tag 'investment-proposal' -> InvestmentProposalApi; no tag -> DefaultApi."""
    return (camel(tag) or "Default") + "Api"


def read_operations(root, cfg=None):
    """All operations of the recorded contracts.
    Returns (operations, sources) where sources describes each config entry (spec count, problems)."""
    cfg = cfg if cfg is not None else load_config(root)
    props = pom_properties(root)
    ops, sources = [], []
    for src in cfg.get("contracts") or []:
        info = {"source": src.get("path") or src.get("maven") or src.get("jar"), "specs": 0, "operations": 0, "problems": []}
        for label, name, txt in iter_source_specs(root, src, cfg, props):
            if name is None:
                info["problems"].append(txt)
                continue
            spec = load_spec_text(txt, name)
            if not isinstance(spec, dict) or not isinstance(spec.get("paths"), dict):
                continue
            info["specs"] += 1
            title = ((spec.get("info") or {}).get("title") or os.path.basename(name).rsplit(".", 1)[0])
            base = ""
            servers = spec.get("servers") or []
            if servers and isinstance(servers[0], dict):
                u = str(servers[0].get("url") or "")
                base = re.sub(r"^[a-z]+://[^/]+", "", u) if "://" in u else u
                base = "" if base in ("/", "") or "{" in base else base.rstrip("/")
            elif spec.get("basePath"):
                base = str(spec["basePath"]).rstrip("/")
            for path, item in spec["paths"].items():
                if not isinstance(item, dict):
                    continue
                for verb in VERBS:
                    op = item.get(verb)
                    if not isinstance(op, dict):
                        continue
                    tags = op.get("tags") or ["default"]
                    oid = op.get("operationId")
                    ops.append({"spec": name, "title": str(title), "version": str((spec.get("info") or {}).get("version") or ""),
                                "verb": verb.upper(), "path": str(path), "base": base,
                                "operationId": str(oid) if oid else None,
                                "method": camel(str(oid), upper=False) if oid else derived_method(str(path), verb),
                                "tags": [str(t) for t in tags], "apis": [api_class_name(str(t)) for t in tags],
                                "summary": (str(op.get("summary") or "").strip() or None),
                                "description": (str(op.get("description") or "").strip()[:600] or None),
                                "deprecated": bool(op.get("deprecated"))})
                    info["operations"] += 1
        sources.append(info)
    return ops, sources

# ----------------------------------------------------------------- discovery


def discover(root, cfg):
    found = {"files": [], "unpacked": [], "inputSpecs": [], "maven": [], "versionProperties": {}}
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in WALK_SKIP and not d.startswith(".")]
        rel_dp = os.path.relpath(dp, root).replace(os.sep, "/")
        in_target = "/target/" in "/" + rel_dp + "/" or "/build/" in "/" + rel_dp + "/"
        if in_target and not re.search(r"contract|openapi|swagger|spec|api", rel_dp, re.I):
            continue
        for f in fns:
            if not f.endswith(SPEC_EXT) or f in ("package.json", "package-lock.json", "tsconfig.json"):
                continue
            p = os.path.join(dp, f)
            try:
                if os.path.getsize(p) > 8 * 1024 * 1024:
                    continue
                head = open(p, encoding="utf-8", errors="replace").read(4000)
            except OSError:
                continue
            if looks_like_spec(head):
                rel = os.path.relpath(p, root).replace(os.sep, "/")
                (found["unpacked"] if in_target else found["files"]).append(rel)
    groups, artifacts, all_groups = set(), set(), set()
    word = re.compile(r"(?:^|[.\-_])(contracts?|api-?specs?|openapi-?specs?|api-?definitions?|service-?contracts?)(?:$|[.\-_])", re.I)
    for p in pom_files(root):
        try:
            txt = re.sub(r"<!--.*?-->", "", open(p, encoding="utf-8", errors="replace").read(), flags=re.S)
        except OSError:
            continue
        rel = os.path.relpath(p, root).replace(os.sep, "/")
        for spec in re.findall(r"<inputSpec>\s*([^<]+?)\s*</inputSpec>", txt):
            found["inputSpecs"].append({"pom": rel, "inputSpec": spec})
        for g in re.findall(r"<[\w.\-]*groupId>\s*([\w.\-]+)\s*</", txt):
            all_groups.add(g)
            if word.search(g) and not g.startswith(NOT_CONTRACT_GROUPS):
                groups.add(g)
        for a in re.findall(r"<[\w.\-]*artifactId>\s*([\w.\-]+)\s*</", txt):
            if word.search(a):
                artifacts.add(a)
    repo = maven_repo(cfg)

    def local_versions(g, a):
        ad = os.path.join(repo, *g.split("."), a)
        return sorted(x for x in os.listdir(ad) if os.path.isdir(os.path.join(ad, x))) if os.path.isdir(ad) else []

    seen = set()
    for g in sorted(groups):
        d = os.path.join(repo, *g.split("."))
        for a in (sorted(os.listdir(d)) if os.path.isdir(d) else []):
            vs = local_versions(g, a)
            if vs and a != "parent":
                seen.add((g, a))
                found["maven"].append({"coordinate": "%s:%s" % (g, a), "localVersions": vs[-3:], "versionCount": len(vs)})
    for a in sorted(artifacts):
        for g in sorted(all_groups):
            vs = local_versions(g, a)
            if vs and (g, a) not in seen:
                seen.add((g, a))
                found["maven"].append({"coordinate": "%s:%s" % (g, a), "localVersions": vs[-3:], "versionCount": len(vs)})
    props = pom_properties(root)
    found["versionProperties"] = {k: v for k, v in sorted(props.items())
                                  if "version" in k.lower() and re.search(r"contract|spec|api", k, re.I)}
    return found


def version_props_for(root, artifact):
    """pom properties that look like the version of an artifact (helps the user pick ${...})."""
    props = pom_properties(root)
    key = artifact.lower().replace("-", "").replace(".", "")
    return {k: v for k, v in props.items() if "version" in k.lower() and
            any(w and w in k.lower().replace("-", "").replace(".", "") for w in (key, key[:8]))}

# ----------------------------------------------------------------- CLI


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["status", "discover", "add", "none", "list"])
    ap.add_argument("root")
    ap.add_argument("--path")
    ap.add_argument("--maven")
    ap.add_argument("--jar")
    ap.add_argument("--spec", help="glob of the spec files to use inside a folder or jar")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    cfg = load_config(root)

    if a.cmd == "status":
        if "contracts" not in cfg:
            print("Not asked yet: no 'contracts' entry in %s." % config_path(root))
            return
        if not cfg["contracts"]:
            print("Recorded: this project has no service contracts.")
            return
        ops, sources = read_operations(root, cfg)
        for s in sources:
            print("%-70s %3d spec(s) %4d operations" % (s["source"][:70], s["specs"], s["operations"]))
            for p in s["problems"]:
                print("    ! " + p)
        print("Total: %d operations." % len(ops))
        return

    if a.cmd == "discover":
        f = discover(root, cfg)
        print(json.dumps(f, indent=1))
        return

    if a.cmd == "none":
        cfg["contracts"] = []
        save_config(root, cfg)
        print("Recorded: no service contracts (%s)." % config_path(root))
        return

    if a.cmd == "add":
        n = sum(1 for x in (a.path, a.maven, a.jar) if x)
        if n != 1:
            sys.exit("Give exactly one of --path, --maven, --jar.")
        entry = {"path": a.path} if a.path else {"maven": a.maven} if a.maven else {"jar": a.jar}
        if a.spec:
            entry["spec"] = a.spec
        trial = {"contracts": [entry], "mavenRepo": cfg.get("mavenRepo")}
        ops, sources = read_operations(root, trial)
        s = sources[0]
        if not ops:
            sys.exit("Not added: no operations could be read from %s.%s" % (
                s["source"], ("\n  ! " + "\n  ! ".join(s["problems"])) if s["problems"] else ""))
        cfg.setdefault("contracts", [])
        if entry not in cfg["contracts"]:
            cfg["contracts"].append(entry)
        save_config(root, cfg)
        print("Added %s: %d spec(s), %d operations (%s)." % (s["source"], s["specs"], s["operations"],
                                                             ", ".join(sorted({o["title"] for o in ops}))[:200]))
        return

    if a.cmd == "list":
        ops, _ = read_operations(root, cfg)
        for o in ops:
            print("%-7s %-55s %-40s %s" % (o["verb"], (o["base"] + o["path"])[:55], (o["apis"][0] + "." + (o["method"] or "?"))[:40],
                                           (o["summary"] or "")[:60]))
        print("%d operations." % len(ops))


if __name__ == "__main__":
    main()
