"""The library's automatic review (run by .github/workflows/review.yml, with the tools from main, never the upload's).

    python3 tools/review.py decide <pr-ref>      -> writes decision=merge|conflict|reject (+ notes) to $GITHUB_OUTPUT
    python3 tools/review.py index                -> rebuilds index.json from plans/
    python3 tools/review.py conflict <pr-ref>    -> on the dev branch: copies the disagreeing plans there
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check as C  # noqa: E402

ROOT = Path.cwd()
NAME = re.compile(r"^plans/([a-z0-9-]{1,80})/([0-9a-f]{16})\.pblp$")


def git(*a) -> str:
    return subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout


def changed(ref: str) -> list[tuple[str, str]]:
    base = git("merge-base", "origin/main", ref).strip()
    out = []
    for ln in git("diff", "--name-status", "--no-renames", base, ref).splitlines():
        st, _, path = ln.partition("\t")
        out.append((st, path))
    return out


def main_plans(slug: str) -> list[tuple[str, dict]]:
    out = []
    for f in sorted((ROOT / "plans" / slug).glob("*.pblp")) if (ROOT / "plans" / slug).exists() else []:
        try:
            out.append((str(f.relative_to(ROOT)), json.loads(f.read_text())))
        except Exception:
            pass
    return out


def decide(ref: str) -> dict:
    files = changed(ref)
    why, new, clash = [], [], []
    if not files:
        why.append("no files")
    for st, path in files:
        m = NAME.match(path)
        if st != "A" or not m:
            why.append(f"only new plans/<title>/<hash>.pblp files can be added ({st} {path})")
            continue
        try:
            raw = git("show", f"{ref}:{path}")
            if len(raw) > 3_000_000:
                raise ValueError("too big")
            p = json.loads(raw)
        except Exception as e:
            why.append(f"{path}: unreadable ({type(e).__name__})")
            continue
        probs = C.check(p)
        if not probs and p["hash"][:16] != m.group(2):
            probs.append("file name doesn't match its hash")
        if not probs and C.slug(p["title"]) != m.group(1):
            probs.append("folder doesn't match its title")
        if probs:
            why.append(f"{path}: " + "; ".join(probs))
            continue
        new.append((path, p))
        for opath, o in main_plans(m.group(1)):
            if o.get("hash") == p["hash"]:
                why.append(f"{path}: already in the library")
            elif C.same_cut(o, p) and C.agreement(o, p) < 0.9:
                clash.append((opath, path, round(C.agreement(o, p), 2)))
    if why:
        return {"decision": "reject", "notes": why}
    if clash:
        return {"decision": "conflict", "notes": [f"{a} vs {b}: {int(s * 100)}% of bleeps agree" for a, b, s in clash],
                "move": sorted({a for a, _, _ in clash}), "new": [p for p, _ in new]}
    return {"decision": "merge", "notes": [f"{p}: {len(x['bleeps'])} bleeps, checks passed" for p, x in new]}


def index() -> None:
    plans = []
    for f in sorted((ROOT / "plans").glob("*/*.pblp")):
        try:
            p = json.loads(f.read_text())
        except Exception:
            continue
        if C.check(p):
            continue
        plans.append({"slug": f.parent.name, "hash": p["hash"], "title": p["title"], "year": p.get("year"),
                      "service": p.get("service", ""), "duration": p.get("duration"), "bleeps": len(p["bleeps"]),
                      "scenes": len(p["scenes"]), "made": p.get("made", "")})
    (ROOT / "index.json").write_text(json.dumps({"version": 1, "count": len(plans), "plans": plans}, indent=1) + "\n")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "decide":
        d = decide(sys.argv[2])
        print(json.dumps(d, indent=1))
        out = os.environ.get("GITHUB_OUTPUT")
        if out:
            with open(out, "a") as f:
                f.write(f"decision={d['decision']}\n")
                f.write("notes<<EOF\n" + "\n".join("- " + n for n in d["notes"]) + "\nEOF\n")
                f.write("move=" + " ".join(d.get("move", [])) + "\n")
                f.write("new=" + " ".join(d.get("new", [])) + "\n")
    elif cmd == "index":
        index()
