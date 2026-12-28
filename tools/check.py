"""Checks a .pblp the same way the DolphinFilter app and the upload service do. Standard library only.

    python3 tools/check.py plans/<slug>/<hash>.pblp ...      -> prints problems, exit 1 if any
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATS = set(json.loads((HERE / "cats.json").read_text()))
RATINGS = {"grandma", "g", "pg", "pg13"}
TOP = {"format", "version", "title", "year", "service", "duration", "timeline", "made", "made_by", "cues", "bleeps",
       "scenes", "heard", "ads", "app", "hash"}
BLEEP = {"s", "e", "cat", "how", "conf", "w", "wid", "ok"}
SCENE = {"s", "e", "kind", "how", "conf"}
MASK = re.compile(r"^[a-z]\*{1,30}$|^$")
HEX = re.compile(r"^[0-9a-f]{16}$")


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (title or "untitled").lower()).strip("-")[:80] or "untitled"


def digest(p: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in p.items() if k != "hash"}, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and -1 <= x <= 6 * 3600 + 600


def check(p) -> list[str]:
    bad = []
    if not isinstance(p, dict) or p.get("format") != "pblp" or p.get("version") != 1:
        return ["not a .pblp file"]
    if set(p) - TOP:
        bad.append("unknown fields: " + ", ".join(sorted(set(p) - TOP)))
    if p.get("hash") != digest(p):
        bad.append("hash does not match")
    t = p.get("title")
    if not isinstance(t, str) or not t.strip() or len(t) > 200:
        bad.append("needs a title")
    if not num(p.get("duration")) or not 60 <= p["duration"] <= 6 * 3600:
        bad.append("duration missing or out of range")
    for k, lim in (("cues", 20000), ("bleeps", 5000), ("scenes", 2000), ("heard", 5000), ("ads", 200), ("made_by", 10)):
        if not isinstance(p.get(k, []), list) or len(p.get(k, [])) > lim:
            bad.append(f"{k}: wrong type or too many")
            return bad
    if any(not (isinstance(c, list) and len(c) == 2 and all(num(x) for x in c)) for c in p.get("cues", [])):
        bad.append("cues hold text or bad times")
    for b in p.get("bleeps", []):
        if not isinstance(b, dict) or set(b) - BLEEP or b.get("cat") not in CATS or not isinstance(b.get("w", ""), str) \
                or not MASK.match(b.get("w", "")) or ("wid" in b and not (isinstance(b["wid"], str) and HEX.match(b["wid"]))) \
                or not isinstance(b.get("ok", []), list) or not set(b.get("ok", [])) <= RATINGS \
                or not all(num(b.get(k)) for k in ("s", "e")) or len(str(b.get("how", ""))) > 40:
            bad.append("a bleep has bad fields")
            break
    for x in p.get("scenes", []):
        if not isinstance(x, dict) or set(x) - SCENE or x.get("kind") not in CATS or not all(num(x.get(k)) for k in ("s", "e")):
            bad.append("a scene has bad fields")
            break
    blob = json.dumps(p)
    if len(blob) > 3_000_000:
        bad.append("too big")
    if max((len(s) for s in re.findall(r'"((?:[^"\\]|\\.)*)"', blob)), default=0) > 200:
        bad.append("holds long text (captions are not allowed)")
    return bad


def agreement(a: dict, b: dict) -> float:
    A, B = a.get("bleeps", []), b.get("bleeps", [])
    if not A and not B:
        return 1.0
    has = lambda xs, y: any(abs(x["s"] - y["s"]) <= 0.5 for x in xs)
    return min(sum(has(B, x) for x in A) / max(1, len(A)), sum(has(A, y) for y in B) / max(1, len(B)))


def same_cut(a: dict, b: dict) -> bool:
    return abs(float(a.get("duration") or 0) - float(b.get("duration") or 0)) <= 5


if __name__ == "__main__":
    bad_any = False
    for f in sys.argv[1:]:
        try:
            probs = check(json.loads(Path(f).read_text()))
        except Exception as e:
            probs = [f"unreadable: {type(e).__name__}"]
        print(f, "ok" if not probs else "; ".join(probs))
        bad_any |= bool(probs)
    sys.exit(1 if bad_any else 0)
