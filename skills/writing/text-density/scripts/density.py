#!/usr/bin/env python3
"""density: fixed-rule helpers for the text-density skill (stdlib only).

  prep <file> [workdir]     copy text, number sentences, plan chunks, surface stats
                            (no workdir: creates a fresh private temp dir and prints it)
  count <workdir>           word count of each drafted summary in coverage.json against its budget
  report <workdir>          validate units.json + coverage.json, compute the density report
  compare <workdir>...      one table across finished reports
"""
import argparse
import json
import math
import re
import sys
import tempfile
import unicodedata
import zlib
from pathlib import Path

WORD = re.compile(r"[^\W_]+(?:['’\-][^\W_]+)*")
SENT_SPLIT = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][\"”’')\]]))\s+(?=[\"'“‘(\[]?[A-Z0-9])")
BLOCK_LINE = re.compile(r"^(#{1,6}\s|[-*+]\s|\d+[.)]\s|\|)")
ABBREV = {
    "mr", "mrs", "ms", "dr", "prof", "st", "jr", "sr", "inc", "ltd", "co", "corp", "vs", "etc", "fig",
    "e.g", "i.e", "cf", "al", "approx", "dept", "est", "gov", "calif", "u.s", "u.k",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec",
}
PUNCT = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-"})
TIERS = ("core", "support", "detail")
TYPES = ("fact", "event", "claim", "argument", "recommendation", "instruction", "definition", "other")
CHUNK_WORDS = 4000
COARSE_ABOVE = 50000
THRESHOLD = 0.9


def words(text):
    return WORD.findall(text)


def norm(s):
    s = unicodedata.normalize("NFKC", s).translate(PUNCT).lower()
    return re.sub(r"\s+", " ", s).strip()


def split_block(block):
    out = []
    for piece in SENT_SPLIT.split(block):
        last = out[-1].split()[-1].rstrip(".").lower() if out else ""
        if out and out[-1].endswith(".") and (last in ABBREV or (len(last) == 1 and last.isalpha())):
            out[-1] += " " + piece
        else:
            out.append(piece)
    return out


def sentences(text):
    out, buf, fence = [], [], False

    def flush():
        if buf:
            out.extend(split_block(" ".join(buf)))
            buf.clear()

    for line in text.splitlines():
        s = line.strip()
        if s.startswith(("```", "~~~")):
            flush()
            fence = not fence
        elif fence:
            if s:
                out.append(s)
        elif not s:
            flush()
        elif BLOCK_LINE.match(s):
            flush()
            out.append(s)
        else:
            buf.append(s)
    flush()
    return [s.strip() for s in out if words(s)]


def surface_stats(text):
    toks = [w.lower() for w in words(text)]
    n = len(toks)
    win = 100
    if n >= win:
        counts, distinct, total = {}, 0, 0.0
        for i, t in enumerate(toks):
            counts[t] = counts.get(t, 0) + 1
            distinct += counts[t] == 1
            if i >= win:
                old = toks[i - win]
                counts[old] -= 1
                distinct -= counts[old] == 0
            if i >= win - 1:
                total += distinct / win
        mattr = total / (n - win + 1)
    else:
        mattr = len(set(toks)) / n if n else 0.0
    seen, rep = set(), 0
    for i in range(n - 2):
        g = (toks[i], toks[i + 1], toks[i + 2])
        rep += g in seen
        seen.add(g)
    raw = norm(text).encode("utf-8")
    return {
        "mattr100": round(mattr, 3),
        "repeated_trigram_rate": round(rep / max(n - 2, 1), 3),
        "zlib_ratio": round(len(zlib.compress(raw, 9)) / max(len(raw), 1), 3),
    }


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        sys.exit(f"cannot read {path}: {getattr(e, 'strerror', None) or e}")


def load_json(path):
    try:
        return json.loads(read_text(path))
    except json.JSONDecodeError as e:
        sys.exit(f"{path}: invalid JSON: {e}")


def cmd_prep(a):
    text = read_text(a.file)
    if a.workdir:
        wd = Path(a.workdir)
        wd.mkdir(parents=True, exist_ok=True)
        stale = [f for f in ("units.json", "coverage.json", "report.json") if (wd / f).exists()]
        if stale:
            sys.exit(f"{wd} already holds {', '.join(stale)} from an earlier run; use a new workdir")
    else:
        wd = Path(tempfile.mkdtemp(prefix="text-density-"))
        print(f"workdir {wd}")
    (wd / "source.txt").write_text(text, encoding="utf-8")
    sents = sentences(text)
    (wd / "sentences.txt").write_text("".join(f"[{i}] {s}\n" for i, s in enumerate(sents, 1)), encoding="utf-8")
    n = sum(len(words(s)) for s in sents)
    chunks, start, acc = [], 1, 0
    for i, s in enumerate(sents, 1):
        acc += len(words(s))
        if acc >= CHUNK_WORDS or i == len(sents):
            chunks.append([start, i, acc])
            start, acc = i + 1, 0
    grain = "coarse" if n > COARSE_ABOVE else "full"
    meta = {"words": n, "sentences": len(sents), "grain": grain, "chunks": chunks, "surface": surface_stats(text)}
    (wd / "prep.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"words {n} | sentences {len(sents)} | grain {grain}")
    for c in chunks:
        print(f"chunk sentences {c[0]}-{c[1]} ({c[2]} words)")
    print(f"next: read {wd / 'sentences.txt'}, write units.json and coverage.json, then run report")


def resolve(uid, units):
    seen = set()
    while units[uid].get("repeat_of"):
        if uid in seen:
            sys.exit(f"units.json: repeat_of cycle at {uid}")
        seen.add(uid)
        uid = units[uid]["repeat_of"]
    return uid


def budget_grid(n_words):
    grid, b = [], 25
    while b < n_words:
        grid.append(b)
        b *= 2
    return grid + [n_words]


def budget_errors(summaries, n_words):
    errs, seen, grid = [], set(), budget_grid(n_words)
    for s in summaries:
        b, n = s["budget"], len(words(s["text"]))
        if b not in grid:
            errs.append(f"budget {b} is not on the schedule {grid}")
        elif b in seen:
            errs.append(f"budget {b} appears twice")
        seen.add(b)
        if not n:
            errs.append(f"budget {b}: text has no words")
        elif n > b:
            errs.append(f"budget {b}: {n} words is over budget")
    return errs


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def is_str(v):
    return isinstance(v, str)


def nonempty_str(v):
    return isinstance(v, str) and bool(v.strip())


def opt(pred):
    return lambda v: v is None or pred(v)


def check(where, obj, spec, errs):
    """spec maps key -> (required, predicate, description); appends a message per bad field."""
    if not isinstance(obj, dict):
        errs.append(f"{where}: must be an object, got {obj!r}")
        return False
    ok = True
    for k, (req, pred, desc) in spec.items():
        if k not in obj:
            if req:
                errs.append(f"{where}: missing {k!r} ({desc})")
                ok = False
        elif not pred(obj[k]):
            errs.append(f"{where}: {k!r} must be {desc}, got {obj[k]!r}")
            ok = False
    return ok


def done(path, errs):
    if errs:
        sys.exit(f"{path}: fix these, then rerun:\n- " + "\n- ".join(errs))


INT_LIST = (lambda v: isinstance(v, list) and all(is_int(x) for x in v), "a list of integer sentence ids")


def load_units(path):
    U, errs = load_json(path), []
    if check(path.name, U, {
        "title": (False, opt(is_str), "a string"),
        "units": (True, lambda v: isinstance(v, list), "a list of unit objects"),
        "trim": (False, lambda v: isinstance(v, list), "a list of trim objects"),
    }, errs):
        for i, u in enumerate(U["units"]):
            check(f"units[{i}]", u, {
                "id": (True, nonempty_str, "a non-empty string"),
                "text": (True, is_str, "a string"),
                "sentences": (True, *INT_LIST),
                "tier": (False, opt(is_str), f"one of {TIERS}"),
                "type": (False, opt(is_str), f"one of {TYPES}"),
                "repeat_of": (False, opt(is_str), "a unit id string"),
                "intentional": (False, lambda v: isinstance(v, bool), "true or false"),
                "why": (False, opt(is_str), "a string"),
            }, errs)
        for i, t in enumerate(U.get("trim", [])):
            check(f"trim[{i}]", t, {
                "sentence": (True, is_int, "an integer sentence id"),
                "reason": (True, nonempty_str, "a non-empty string"),
                "phrase": (False, opt(is_str), "a string copied from the sentence"),
            }, errs)
    done(path, errs)
    return U


def load_summaries(path):
    C, errs = load_json(path), []
    if check(path.name, C, {"summaries": (True, lambda v: isinstance(v, list), "a list of summary objects")}, errs):
        for i, s in enumerate(C["summaries"]):
            if check(f"summaries[{i}]", s, {
                "budget": (True, is_int, "an integer word budget"),
                "text": (True, is_str, "a string"),
                "covered": (True, lambda v: isinstance(v, list), "a list of {unit, quote} objects (may be empty)"),
            }, errs):
                for j, c in enumerate(s["covered"]):
                    check(f"summaries[{i}].covered[{j}]", c, {
                        "unit": (True, nonempty_str, "a unit id string"),
                        "quote": (True, is_str, "a verbatim quote string from the summary"),
                    }, errs)
    done(path, errs)
    return C["summaries"]


SURFACE = {k: (True, is_num, "a number") for k in ("mattr100", "repeated_trigram_rate", "zlib_ratio")}


def load_prep(path):
    P, errs = load_json(path), []
    if check(path.name, P, {
        "words": (True, lambda v: is_int(v) and v >= 0, "a non-negative integer"),
        "grain": (True, lambda v: v in ("full", "coarse"), "\"full\" or \"coarse\""),
        "surface": (True, lambda v: isinstance(v, dict), "an object"),
    }, errs):
        check(f"{path.name} surface", P["surface"], SURFACE, errs)
    done(path, errs)
    return P


def load_report(path):
    R, errs = load_json(path), []
    if check(path.name, R, {
        "title": (True, is_str, "a string"),
        "words": (True, is_int, "an integer"),
        "units_unique": (True, is_int, "an integer"),
        "tiers": (True, lambda v: isinstance(v, dict), "an object"),
        "density_per_100w": (True, is_num, "a number"),
        "w90_core": (True, opt(is_int), "an integer or null"),
        "w90_all": (True, opt(is_int), "an integer or null"),
        "compress_core": (True, opt(is_num), "a number or null"),
        "compress_all": (True, opt(is_num), "a number or null"),
        "repetition": (True, opt(is_num), "a number or null"),
        "max_budget": (True, opt(is_int), "an integer or null"),
        "grain": (True, is_str, "a string"),
    }, errs):
        check(f"{path.name} tiers", R["tiers"], {"core": (True, is_int, "an integer")}, errs)
    done(path, errs)
    return R


def cmd_report(a):
    wd = Path(a.workdir)
    text = read_text(wd / "source.txt")
    sents = sentences(text)
    n_words = sum(len(words(s)) for s in sents)
    meta = load_prep(wd / "prep.json")
    U = load_units(wd / "units.json")
    cov = wd / "coverage.json"
    summaries = load_summaries(cov) if cov.exists() else []

    errs, units = [], {}
    for u in U["units"]:
        uid = u["id"]
        if uid in units:
            errs.append(f"unit id duplicated: {uid!r}")
            continue
        if not u["text"].strip():
            errs.append(f"{uid}: text must be a non-empty string")
        if not u.get("repeat_of") and u.get("tier") not in TIERS:
            errs.append(f"{uid}: tier must be one of {TIERS}")
        if not u.get("repeat_of") and u.get("type") not in TYPES:
            errs.append(f"{uid}: type must be one of {TYPES}")
        if not u["sentences"] or any(not 1 <= s <= len(sents) for s in u["sentences"]):
            errs.append(f"{uid}: sentences must be a non-empty list of ids 1..{len(sents)}")
        if u.get("repeat_of"):
            if u["repeat_of"] not in units:
                errs.append(f"{uid}: repeat_of {u['repeat_of']!r} must name an earlier valid unit")
                continue
            orig = units[resolve(u["repeat_of"], units)]
            u["tier"], u["type"] = orig.get("tier"), orig.get("type")
        units[uid] = u
    for t in U.get("trim", []):
        if not 1 <= t["sentence"] <= len(sents):
            errs.append(f"trim sentence must be an id 1..{len(sents)}: {t}")
        elif t.get("phrase") and norm(t["phrase"]) not in norm(sents[t["sentence"] - 1]):
            errs.append(f"trim phrase not found in sentence [{t['sentence']}]: {t['phrase']!r}")
    has_ideas = any(not u.get("repeat_of") for u in units.values())
    if has_ideas and not summaries:
        errs.append("coverage.json has no summaries")
    errs += budget_errors(summaries, n_words)
    budgets = [s["budget"] for s in summaries]
    if errs:
        sys.exit("fix these, then rerun report:\n- " + "\n- ".join(errs))

    unique = [u for u in units.values() if not u.get("repeat_of")]
    repeats = [u for u in units.values() if u.get("repeat_of")]
    unplanned = sum(not u.get("intentional") for u in repeats)
    tiers = {t: sum(u["tier"] == t for u in unique) for t in TIERS}
    core_ids = {u["id"] for u in unique if u["tier"] == "core"}
    all_ids = {u["id"] for u in unique}

    curve, rejected = [], []
    for s in sorted(summaries, key=lambda s: s["budget"]):
        body = norm(s["text"])
        covered = set()
        for c in s["covered"]:
            uid = c["unit"]
            if uid not in units:
                rejected.append((s["budget"], uid, "unknown unit"))
                continue
            q = norm(c["quote"])
            if not q or q not in body:
                rejected.append((s["budget"], uid, "quote not found in summary"))
                continue
            covered.add(resolve(uid, units))
        kc, ka = len(covered & core_ids), len(covered & all_ids)
        curve.append({
            "budget": s["budget"],
            "words": len(words(s["text"])),
            "core": kc / len(core_ids) if core_ids else None,
            "all": ka / len(all_ids) if all_ids else None,
            "core_kept": kc,
            "all_kept": ka,
        })

    def w90(key):
        return next((r["budget"] for r in curve if r[key] is not None and r[key] >= THRESHOLD), None)

    def ratio(w):
        return math.floor(10 * n_words / w) / 10 if w else None

    rep = {
        "title": U.get("title") or wd.name,
        "grain": meta["grain"],
        "words": n_words,
        "units_raw": len(units),
        "units_unique": len(unique),
        "tiers": tiers,
        "density_per_100w": round(100 * len(unique) / n_words, 2) if n_words else 0.0,
        "repetition": round((len(unique) + unplanned) / len(unique), 2) if unique else None,
        "repeats_unplanned": unplanned,
        "repeats_intentional": len(repeats) - unplanned,
        "w90_core": w90("core"),
        "w90_all": w90("all"),
        "compress_core": ratio(w90("core")),
        "compress_all": ratio(w90("all")),
        "max_budget": max(budgets) if budgets else None,
        "curve": curve,
        "surface": meta["surface"],
    }
    (wd / "report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")

    def fmt_w90(v, ids):
        if not ids:
            return "n/a (no units of this kind)"
        return f"{v} words" if v else f"not reached within a {rep['max_budget']}-word budget"

    def fmt_ratio(v):
        return f"≥ {v}×" if v else "n/a"

    def pct(v, k):
        return "n/a" if v is None else f"{v:.0%} ({k})"

    def clip(s, n=90):
        return s if len(s) <= n else s[: n - 1] + "…"

    out = [
        f"# Text density: {rep['title']}",
        "",
        "| Measure | Value | Meaning |",
        "|---|---|---|",
        f"| Words | {n_words:,} | Source length |",
        f"| Unique ideas | {len(unique)} (core {tiers['core']} · support {tiers['support']} · detail {tiers['detail']}) | Ideas after merging repeats |",
        f"| Core points | {tiers['core']} | Points a summary can't drop |",
        f"| Density | {rep['density_per_100w']} ideas / 100 words | How tightly it is written |",
        f"| W90 core | {fmt_w90(rep['w90_core'], core_ids)} | Shortest observed summary keeping 90% of core points |",
        f"| W90 all | {fmt_w90(rep['w90_all'], all_ids)} | Shortest observed summary keeping 90% of all ideas |",
        f"| Compression | core {fmt_ratio(rep['compress_core'])} · all {fmt_ratio(rep['compress_all'])} | Words ÷ W90: how much shorter the content can be said. Near 1× = every word carries content |",
        f"| Repetition | {'n/a' if rep['repetition'] is None else rep['repetition']} ({unplanned} unplanned repeats; {len(repeats) - unplanned} intentional, not counted) | (unique + unplanned repeats) ÷ unique; 1.00 = nothing said twice by accident |",
        f"| Grain | {rep['grain']} | coarse = detail ideas not extracted |",
        "",
        "## Coverage curve",
        "",
        f"| Budget | Words used | Core kept (of {len(core_ids)}) | All kept (of {len(all_ids)}) |",
        "|---|---|---|---|",
    ]
    out += [f"| {r['budget']} | {r['words']} | {pct(r['core'], r['core_kept'])} | {pct(r['all'], r['all_kept'])} |" for r in curve]
    if not curve:
        out.append("| — | — | — | — |")
    if rejected:
        out += ["", f"Rejected coverage claims ({len(rejected)}; counted as not kept):"]
        out += [f"- budget {b}: {u} ({why})" for b, u, why in rejected]
    out += ["", "## Repeated ideas", ""]
    if repeats:
        for u in repeats:
            orig = units[resolve(u["id"], units)]
            tag = " · intentional" + (f": {u['why']}" if u.get("why") else "") if u.get("intentional") else ""
            out.append(f"- {clip(orig['text'])} (sentences {orig['sentences']} → {u['sentences']}){tag}")
    else:
        out.append("None.")
    out += ["", "## Trim candidates (your call)", ""]
    trims = U.get("trim", [])
    out += [
        f"- [{t['sentence']}] \"{clip(t.get('phrase') or sents[t['sentence'] - 1], 70)}\": {t['reason']}" for t in trims
    ] or ["None."]
    sf = rep["surface"]
    out += [
        "",
        f"Surface (fixed rules): vocabulary variety MATTR {sf['mattr100']} · repeated 3-word phrases {sf['repeated_trigram_rate']:.1%} · zlib ratio {sf['zlib_ratio']}",
        "Idea counts and coverage are model judgments: compare texts scored in the same run. Quotes are checked for presence, not meaning. W90 is the smallest budget tried, an upper bound, not a proven minimum; compression is rounded down.",
    ]
    print("\n".join(out))


def cmd_count(a):
    wd = Path(a.workdir)
    n_words = load_prep(wd / "prep.json")["words"]
    summaries = load_summaries(wd / "coverage.json")
    for s in summaries:
        print(f"budget {s['budget']}: {len(words(s['text']))} words")
    print(f"schedule: {budget_grid(n_words)} (last = source length)")
    errs = budget_errors(summaries, n_words)
    print("\n".join(f"PROBLEM: {e}" for e in errs) or "all budgets OK")
    if errs:
        sys.exit(1)


def cmd_compare(a):
    rows = [load_report(Path(d) / "report.json") for d in a.workdirs]
    print("| Text | Words | Unique ideas | Core | Ideas/100w | W90 core | W90 all | Compression core / all | Repetition | Grain |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        def f(v, n):
            return "n/a" if not n else (v or f"not reached ≤{r['max_budget']}")
        g = lambda v: f"≥{v}×" if v else "n/a"
        rp = "n/a" if r["repetition"] is None else r["repetition"]
        print(f"| {r['title']} | {r['words']:,} | {r['units_unique']} | {r['tiers']['core']} | {r['density_per_100w']} | "
              f"{f(r['w90_core'], r['tiers']['core'])} | {f(r['w90_all'], r['units_unique'])} | "
              f"{g(r['compress_core'])} / {g(r['compress_all'])} | {rp} | {r['grain']} |")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="density", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("prep")
    s.add_argument("file")
    s.add_argument("workdir", nargs="?")
    s.set_defaults(fn=cmd_prep)
    s = sub.add_parser("report")
    s.add_argument("workdir")
    s.set_defaults(fn=cmd_report)
    s = sub.add_parser("count")
    s.add_argument("workdir")
    s.set_defaults(fn=cmd_count)
    s = sub.add_parser("compare")
    s.add_argument("workdirs", nargs="+")
    s.set_defaults(fn=cmd_compare)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
