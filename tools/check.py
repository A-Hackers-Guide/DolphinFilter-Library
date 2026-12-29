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
       "scenes", "heard", "ads", "app", "hash", "watch"}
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


# the streaming sites a plan may point at ("watch": the title's own page there); nothing else is ever linked
WATCH_HOSTS = {"www.hbomax.com", "app.roku.com", "www.nick.com", "www.disneyplus.com", "disneyplus.com", "www.netflix.com", "www.hulu.com", "play.hbomax.com", "play.max.com", "www.max.com", "www.amazon.com", "www.primevideo.com", "tv.apple.com", "www.peacocktv.com", "www.paramountplus.com", "www.starz.com", "www.mgmplus.com", "www.amcplus.com", "www.discoveryplus.com", "www.britbox.com", "www.crunchyroll.com", "app.plex.tv", "watch.plex.tv", "tubitv.com", "pluto.tv", "therokuchannel.roku.com", "www.pbs.org", "www.philo.com", "watch.sling.com", "www.fubo.tv", "tv.youtube.com", "pbskids.org", "disneynow.com", "www.nickjr.com", "www.cartoonnetwork.com", "www.youtubekids.com", "www.youtube.com", "youtube.com", "mubi.com", "www.criterionchannel.com", "www.shudder.com", "www.bet.plus", "acorn.tv", "athome.fandango.com", "www.kanopy.com", "www.hoopladigital.com", "curiositystream.com", "www.greatamericanpureflix.com", "www.angel.com", "www.hallmarkplus.com", "www.gominno.com", "try.frndlytv.com", "watch.frndlytv.com", "upfaithandfamily.com", "play.xumo.com", "archive.org", "stream.directv.com", "www.espn.com", "www.dazn.com", "www.nfl.com", "www.mlb.com", "www.nba.com", "www.twitch.tv", "kick.com", "vimeo.com", "www.dailymotion.com", "nebula.tv", "www.dropout.tv", "rumble.com", "odysee.com", "www.facebook.com", "www.tiktok.com", "www.instagram.com", "www.reddit.com"}


def watch_url(u) -> str:
    """a title's page on a known streaming site, cleaned (https, no tracking query), else ''"""
    from urllib.parse import urlsplit
    u = str(u or "").strip()
    if len(u) > 200 or any(c in u for c in "\"'<> \t\n"):
        return ""
    try:
        x = urlsplit(u)
    except ValueError:
        return ""
    if x.scheme != "https" or x.hostname not in WATCH_HOSTS or x.username or x.password or x.port:
        return ""
    if not re.fullmatch(r"[A-Za-z0-9/_.%~-]{0,160}", x.path or ""):
        return ""
    v = re.search(r"(?:^|&)v=([A-Za-z0-9_-]{6,20})(?:&|$)", x.query or "") if x.hostname.endswith("youtube.com") else None
    q = f"v={v.group(1)}" if v else ""
    return f"https://{x.hostname}{x.path}" + (f"?{q}" if q else "")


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
    if "watch" in p and watch_url(p["watch"]) != p["watch"]:
        bad.append("watch must be a title page on a known streaming site")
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
