#!/usr/bin/env python3
"""
JVM Compass code map - description helper (stdlib only, offline).

Keeps .project-map/descriptions.json: one plain-English description per class, function, module and
for the whole app. Each description remembers the code hash it was written for, so after a re-scan
only new or changed code shows up as pending.

Commands:
  status   <root>                          counts: described / pending / out of date, per tier
  pending  <root> [--limit 40] [--scope core|all] [--tier simple|complex|all] [--name NAME] [--shard I/N]
                                           writes .project-map/pending.json (or pending-NAME.json): a batch
  apply    <root> [--file F | --name NAME] merges {"id": "description", ...} from answers.json (or
                                           answers-NAME.json) into descriptions.json

Tiers and shards let several workers describe at the same time, each with its own --name:
  simple   classes and ordinary functions, whatever their layer (a small model is enough)
  complex  long functions and functions with several outside calls, then modules and the app overview
  --shard 1/2 and --shard 2/2 split one tier between two workers without overlap.
  endpoints <root>                         lists every API endpoint and its handler
  trace    <root> <text> [--depth 6]       prints the call tree of a function (match by id substring)
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time

if sys.version_info < (3, 8):  # keep this check before anything that needs a newer Python
    sys.exit("ERROR: the code map needs Python 3.8 or newer, this is Python %d.%d. "
             "Run scripts/check_python.py for how to fix it." % sys.version_info[:2])

OUT_DIR = ".project-map"
CORE_LAYERS = {"controller", "service", "listener", "scheduler", "client", "security", "errorhandler", "component"}
NO_METHOD_LAYERS = {"entity", "model", "exception"}
# A function goes to the complex tier only when it is long or talks to several outside systems. The layer
# does not decide it: in a blind test on a Spring Boot project, a small model described service, listener and
# client functions as accurately as a larger one, while about a third of those "service" functions were
# trivial helpers.
COMPLEX_MIN_LINES = 30
COMPLEX_MIN_OUTSIDE_CALLS = 2


def tier_of(data, i, k):
    """'complex' for long or outside-heavy functions and for modules / app, 'simple' for the rest."""
    if k == "class":
        return "simple"
    if k == "function":
        m = data["methods"][i]
        span = (m.get("endLine") or m["line"]) - m["line"]
        if span >= COMPLEX_MIN_LINES or len(m.get("ext") or []) >= COMPLEX_MIN_OUTSIDE_CALLS:
            return "complex"
        return "simple"
    return "complex"


def in_shard(i, shard):
    """Stable split of ids between workers: shard is (index, count) with index counted from 1."""
    if not shard:
        return True
    idx, count = shard
    return int(hashlib.sha1(i.encode()).hexdigest()[:8], 16) % count == idx - 1


def parse_shard(text):
    if not text:
        return None
    try:
        idx, count = (int(x) for x in text.split("/"))
    except ValueError:
        sys.exit("--shard must look like 1/2")
    if not 1 <= idx <= count:
        sys.exit("--shard index must be between 1 and the shard count, e.g. 1/2 or 2/2")
    return idx, count


def batch_file(out, kind, name):
    return os.path.join(out, "%s-%s.json" % (kind, name) if name else "%s.json" % kind)


class DescLock:
    """Lets several workers apply answers at the same time without losing each other's descriptions."""

    def __init__(self, out):
        self.p = os.path.join(out, "descriptions.lock")

    def __enter__(self):
        for _ in range(600):
            try:
                os.close(os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return self
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(self.p) > 120:  # left over from a crashed run
                        os.remove(self.p)
                        continue
                except OSError:
                    pass
                time.sleep(0.1)
        sys.exit("descriptions.json is locked by another run (%s). Delete the file if no run is active." % self.p)

    def __exit__(self, *exc):
        try:
            os.remove(self.p)
        except OSError:
            pass



def kotlin_sig(m):
    params = ", ".join("%s: %s" % (p["name"], p["type"]) for p in m["params"])
    name = "constructor" if m["name"] == "<init>" else "fun " + m["name"]
    return "%s(%s)%s" % (name, params, (": " + m["ret"]) if m["ret"] and m["ret"] != "Unit" else "")

def load(root):
    out = os.path.join(root, OUT_DIR)
    dp = os.path.join(out, "data.json")
    if not os.path.isfile(dp):
        sys.exit("No scan found. Run scan.py first.")
    data = json.load(open(dp, encoding="utf-8"))
    desc_p = os.path.join(out, "descriptions.json")
    desc = json.load(open(desc_p, encoding="utf-8")) if os.path.isfile(desc_p) else {}
    return out, data, desc, desc_p


def short(mid):
    cls, rest = mid.split("#", 1)
    return cls.split(".")[-1] + "." + rest.split("(")[0]


def is_trivial(m, data):
    if m.get("builtin"):
        return True
    n = m["name"]
    span = (m.get("endLine") or m["line"]) - m["line"]
    if n in ("equals", "hashCode", "toString", "main"):
        return True
    if re.match(r"^(get|set|is|has|with)[A-Z]", n) and span <= 3:
        snip = m.get("snippet") or ""
        body = snip[snip.find("{") + 1:snip.rfind("}")] if "{" in snip else ""
        if re.fullmatch(r"\s*(return\s+(this\.)?\w+\s*;|this\.\w+\s*=\s*\w+\s*;(\s*return\s+this\s*;)?)\s*", body) or \
                (not snip and data["classes"].get(m["cls"], {}).get("layer") not in CORE_LAYERS):
            return True
    if m.get("ctor") and span <= 6:
        return True
    cls = data["classes"].get(m["cls"], {})
    if cls.get("layer") in NO_METHOD_LAYERS:
        return True
    if cls.get("kind") == "interface" and cls.get("implementedBy"):
        return True  # described on the implementation
    return False


def module_hash(data, mid):
    ids = sorted(c for c, v in data["classes"].items() if v["module"] == mid)
    return hashlib.sha1("|".join(ids).encode()).hexdigest()[:16]


def app_hash(data):
    return hashlib.sha1("|".join(sorted(m["id"] for m in data["modules"])).encode()).hexdigest()[:16]


def targets(data, scope):
    """All (id, kind, hash) that should have a description, in the order they should be written."""
    cls_items, meth_items = [], []
    for cid, c in data["classes"].items():
        if c["layer"] == "app":
            continue
        cls_items.append((cid, "class", c["hash"], c["layer"]))
    layer_rank = {l: i for i, l in enumerate(["controller", "listener", "scheduler", "service", "client",
                                              "component", "security", "errorhandler", "repository", "mapper",
                                              "config", "util", "other"])}
    for mid, m in data["methods"].items():
        if is_trivial(m, data):
            continue
        c = data["classes"][m["cls"]]
        if scope == "core":
            if c["layer"] not in CORE_LAYERS:
                continue
            span = (m.get("endLine") or m["line"]) - m["line"]
            if "private" in m["mods"] and span < 5:
                continue
        meth_items.append((mid, "function", m["hash"], c["layer"]))
    cls_items.sort(key=lambda x: (layer_rank.get(x[3], 20), x[0]))
    meth_items.sort(key=lambda x: (0 if data["methods"][x[0]].get("endpoint") or data["methods"][x[0]].get("trigger") else 1,
                                   layer_rank.get(x[3], 20), x[0]))
    mods = [("module:" + m["id"], "module", module_hash(data, m["id"]), "") for m in data["modules"]]
    return [(i, k, h) for i, k, h, _ in cls_items + meth_items] + [(i, k, h) for i, k, h, _ in mods] + \
           [("app", "app", app_hash(data))]


def state(data, desc, scope):
    todo, stale, done = [], [], 0
    for i, k, h in targets(data, scope):
        d = desc.get(i)
        if not d:
            todo.append((i, k, h))
        elif d.get("hash") != h:
            stale.append((i, k, h))
        else:
            done += 1
    return todo, stale, done


def item_payload(data, desc, i, k):
    if k == "class":
        c = data["classes"][i]
        return {"id": i, "kind": "class", "layer": c["layer"], "type": c["kind"], "annotations": c["anns"],
                "annotationArgs": c.get("annArgs", {}), "javadoc": c.get("doc") or None,
                "extends": c.get("extends"), "implements": c.get("implements"),
                "fields": ["%s %s" % (f["type"], f["name"]) for f in c["fields"]][:40],
                "functions": [data["methods"][m]["name"] for m in c["methods"] if m in data["methods"]][:60],
                "file": c["file"]}
    if k == "function":
        m = data["methods"][i]
        return {"id": i, "kind": "function", "class": data["classes"][m["cls"]]["name"],
                "classLayer": data["classes"][m["cls"]]["layer"],
                "signature": kotlin_sig(m) if data["classes"][m["cls"]].get("lang") == "kotlin" else
                             "%s %s(%s)" % (m["ret"], m["name"], ", ".join("%s %s" % (p["type"], p["name"]) for p in m["params"])),
                "language": data["classes"][m["cls"]].get("lang", "java"),
                "annotations": m.get("annArgs") or m["anns"], "endpoint": m.get("endpoint"),
                "trigger": m.get("trigger"), "javadoc": m.get("doc") or None,
                "calls": [short(c["to"]) for c in m["calls"]],
                "outside": ["%s.%s %s%s" % (e["type"], e["call"], e.get("target") or "",
                                            (" - " + e["summary"]) if e.get("summary") else "") for e in m.get("ext", [])],
                "apiContract": m.get("contract"),
                "code": m.get("snippet", "")[:4000]}
    if k == "module":
        mid = i.split(":", 1)[1]
        cls = [c for c in data["classes"].values() if c["module"] == mid]
        return {"id": i, "kind": "module", "classes": [{"name": c["name"], "layer": c["layer"],
                                                        "description": (desc.get(c["id"]) or {}).get("text")} for c in cls]}
    return {"id": "app", "kind": "app", "project": data["meta"]["project"],
            "modules": [{"name": m["name"], "description": (desc.get("module:" + m["id"]) or {}).get("text")}
                        for m in data["modules"]],
            "endpoints": data["meta"]["endpoints"]}


def cmd_status(a):
    out, data, desc, _ = load(a.root)
    for scope in ("core", "all"):
        todo, stale, done = state(data, desc, scope)
        tiers = {"simple": 0, "complex": 0}
        for i, k, h in todo + stale:
            tiers[tier_of(data, i, k)] += 1
        print("%-4s scope: %d described, %d new to describe, %d out of date (code changed); to do by tier: "
              "%d simple, %d complex" % (scope, done, len(todo), len(stale), tiers["simple"], tiers["complex"]))


def cmd_pending(a):
    out, data, desc, _ = load(a.root)
    todo, stale, done = state(data, desc, a.scope)
    queue = stale + todo
    # modules and app go last: they need the class descriptions of every tier first
    first = [q for q in queue if q[1] in ("class", "function")]
    later = [q for q in queue if q[1] not in ("class", "function")]
    shard = parse_shard(a.shard)
    mine = [q for q in first if (a.tier == "all" or tier_of(data, q[0], q[1]) == a.tier) and in_shard(q[0], shard)]
    waiting = None
    if mine:
        batch = mine[:a.limit]
    elif first:  # only the other tier's (or other shards') items are left
        batch = []
        waiting = len(first)
    elif a.tier == "simple" or shard and shard[0] != 1:  # modules and the app are written by one worker only
        batch = []
    else:  # modules first; the app overview is written from the module descriptions
        mods = [q for q in later if q[1] == "module"]
        batch = mods[:a.limit] if mods else later[:a.limit]
    queue = [q for q in queue if a.tier == "all" or q[1] not in ("class", "function") and a.tier == "complex"
             or q[1] in ("class", "function") and tier_of(data, q[0], q[1]) == a.tier and in_shard(q[0], shard)]
    items = [item_payload(data, desc, i, k) for i, k, h in batch]
    for it, (i, k, h) in zip(items, batch):
        if i in desc:
            it["previousDescription"] = desc[i].get("text")
    pp = batch_file(out, "pending", a.name)
    json.dump({"remaining_after_this_batch": len(queue) - len(batch), "items": items}, open(pp, "w", encoding="utf-8"), indent=1)
    print("%d items in this batch (%d out of date), %d more after it. Wrote %s" %
          (len(batch), sum(1 for b in batch if b in stale), len(queue) - len(batch), pp))
    if waiting:
        print("Nothing for tier '%s'%s right now: %d items of other tiers or shards are still pending. Modules and "
              "the app overview come after them." % (a.tier, " shard " + a.shard if shard else "", waiting))
    elif not batch and shard and shard[0] != 1 and a.tier != "simple" and later:
        print("Nothing for shard %s: the modules and the app overview are written by shard 1." % a.shard)
    elif not batch:
        print("Nothing to describe - all done for scope '%s'%s." % (a.scope, "" if a.tier == "all" else ", tier '%s'" % a.tier))


def cmd_apply(a):
    out, data, _, desc_p = load(a.root)
    fp = a.file or batch_file(out, "answers", a.name)
    if not os.path.isfile(fp):
        sys.exit("No answers file at " + fp)
    try:
        ans = json.load(open(fp, encoding="utf-8"))
    except ValueError as e:
        sys.exit("The answers file is not valid JSON (%s): %s" % (fp, e))
    with DescLock(out):
        desc = json.load(open(desc_p, encoding="utf-8")) if os.path.isfile(desc_p) else {}
        ok, bad = merge_answers(data, desc, ans)
        json.dump(desc, open(desc_p + ".tmp", "w", encoding="utf-8"), indent=0, sort_keys=True)
        os.replace(desc_p + ".tmp", desc_p)
    if os.path.basename(fp).startswith("answers"):
        os.remove(fp)
    print("Saved %d descriptions." % ok + (" Unknown ids skipped: %s" % ", ".join(bad[:10]) if bad else ""))
    todo, stale, done = state(data, desc, a.scope)
    print("Remaining in '%s' scope: %d new, %d out of date." % (a.scope, len(todo), len(stale)))


def merge_answers(data, desc, ans):
    hashes = {i: h for i, k, h in targets(data, "all")}
    ok, bad = 0, []
    for i, text in ans.items():
        if not isinstance(text, str) or not text.strip():
            continue
        if i in hashes:
            h = hashes[i]
        elif i in data["methods"]:
            h = data["methods"][i]["hash"]
        elif i in data["classes"]:
            h = data["classes"][i]["hash"]
        else:
            bad.append(i)
            continue
        desc[i] = {"text": " ".join(text.split()), "hash": h}
        ok += 1
    return ok, bad


def cmd_endpoints(a):
    out, data, desc, _ = load(a.root)
    rows = [(m["endpoint"]["path"], m["endpoint"]["verb"], mid) for mid, m in data["methods"].items() if m.get("endpoint")]
    for path, verb, mid in sorted(rows):
        print("%-7s %-45s %s" % (verb, path, mid))
    trig = [(m["trigger"]["kind"], m["trigger"]["detail"], mid) for mid, m in data["methods"].items() if m.get("trigger")]
    if trig:
        print("\nTriggered automatically:")
        for k, d, mid in sorted(trig):
            print("%-10s %-35s %s" % (k, d[:35], mid))


def cmd_trace(a):
    out, data, desc, _ = load(a.root)
    hits = [mid for mid in data["methods"] if a.text in mid]
    if not hits:
        sys.exit("No function id contains: " + a.text)
    if len(hits) > 1 and not any(h == a.text for h in hits):
        exact = [h for h in hits if h.split("#")[1].startswith(a.text.split("#")[-1].split("(")[0] + "(")]
        if len(hits) > 1 and len(exact) != 1:
            print("Several matches, be more specific:")
            for h in hits[:30]:
                print("  " + h)
            return
        hits = exact
    root_id = hits[0] if a.text not in data["methods"] else a.text

    def walk(mid, depth, path):
        m = data["methods"].get(mid)
        if not m:
            return
        d = (desc.get(mid) or {}).get("text") or m.get("doc") or ""
        tag = ""
        if m.get("endpoint"):
            tag = " [%s %s]" % (m["endpoint"]["verb"], m["endpoint"]["path"])
        if m.get("trigger"):
            tag = " [%s: %s]" % (m["trigger"]["kind"], m["trigger"]["detail"])
        print("  " * depth + "- " + mid + tag + (("  -- " + d[:120]) if d else ""))
        for e in m.get("ext", []):
            print("  " * (depth + 1) + "=> outside: %s.%s %s" % (e["type"], e["call"], e.get("target") or ""))
        if depth >= a.depth:
            if m["calls"]:
                print("  " * (depth + 1) + "...")
            return
        for c in m["calls"]:
            t = data["methods"].get(c["to"])
            if t and data["classes"][t["cls"]]["layer"] in ("model", "entity") and re.match(r"^(get|set|is|has)[A-Z]|^(builder|build|of|valueOf|values|toString|equals|hashCode)$", t["name"]):
                continue
            if c["to"] in path:
                print("  " * (depth + 1) + "- " + c["to"] + "  (recursive, see above)")
                continue
            walk(c["to"], depth + 1, path | {c["to"]})

    walk(root_id, 0, {root_id})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("status"); p.add_argument("root"); p.set_defaults(f=cmd_status)
    p = sub.add_parser("pending"); p.add_argument("root"); p.add_argument("--limit", type=int, default=40)
    p.add_argument("--scope", default="core", choices=["core", "all"])
    p.add_argument("--tier", default="all", choices=["simple", "complex", "all"])
    p.add_argument("--name", help="worker name: uses pending-NAME.json / answers-NAME.json")
    p.add_argument("--shard", help="I/N: take only this worker's share of the tier, e.g. 1/2")
    p.set_defaults(f=cmd_pending)
    p = sub.add_parser("apply"); p.add_argument("root"); p.add_argument("--file"); p.add_argument("--name")
    p.add_argument("--scope", default="core", choices=["core", "all"]); p.set_defaults(f=cmd_apply)
    p = sub.add_parser("endpoints"); p.add_argument("root"); p.set_defaults(f=cmd_endpoints)
    p = sub.add_parser("trace"); p.add_argument("root"); p.add_argument("text"); p.add_argument("--depth", type=int, default=6)
    p.set_defaults(f=cmd_trace)
    a = ap.parse_args()
    a.root = os.path.abspath(a.root)
    a.f(a)


if __name__ == "__main__":
    main()
