#!/usr/bin/env python3
"""Merge claude.json + github.json into stats, inline them into template.html -> out/shipped.html

Usage: build.py [--year 2026] [--bulk 20000] [--vibe 2000]
"""
import argparse, collections, json, os, re
from datetime import datetime, date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def github_stats(g, year, bulk, vibe):
    out = {}
    for y in (year - 1, year):
        rows, skipped = [], []
        for c in g["commits"]:
            t = datetime.fromisoformat(c["date"].replace("Z", "+00:00")).astimezone()
            if t.year != y:
                continue
            (skipped if c["add"] + c["del"] > bulk else rows).append((t, c))
        days = collections.defaultdict(lambda: [0, 0, 0])  # commits, add, del
        months = [0] * 12
        hours = [0] * 24
        repos = collections.defaultdict(lambda: [0, 0, 0])
        langs = collections.Counter()
        flangs = collections.Counter()
        cats = collections.Counter()
        for t, c in rows:
            for l_, v_ in (c.get("langs") or {}).items():
                flangs[l_] += v_
            for l_, v_ in (c.get("cats") or {}).items():
                cats[l_] += v_
            d = days[t.date().isoformat()]
            d[0] += 1; d[1] += c["add"]; d[2] += c["del"]
            months[t.month - 1] += c["add"] + c["del"]
            hours[t.hour] += 1
            r = repos[c["repo"]]
            r[0] += 1; r[1] += c["add"]; r[2] += c["del"]
            langs[c["lang"] or "Other"] += c["add"] + c["del"]
        add = sum(v[1] for v in days.values()); dele = sum(v[2] for v in days.values())
        ds = sorted(days)
        streak = best = 0
        prev = None
        for s in ds:
            dt = date.fromisoformat(s)
            streak = streak + 1 if prev and dt - prev == timedelta(days=1) else 1
            best = max(best, streak); prev = dt
        busiest = max(days.items(), key=lambda kv: kv[1][1] + kv[1][2], default=(None, [0, 0, 0]))
        top_repos = sorted(repos.items(), key=lambda kv: -(kv[1][1] + kv[1][2]))[:5]
        # repos started this year, commit message personality, gap, vibe share
        rc = collections.Counter(); created = {}
        for _, c in rows + skipped:
            rc[c["repo"]] += 1; created[c["repo"]] = (c.get("created") or "")[:4]
        started = [r for r in rc if created.get(r) == str(y)]
        msgs = [c.get("msg", "") for _, c in rows if c.get("msg")]
        words = collections.Counter()
        for m in msgs:
            mm = re.match(r"^(\w+)(\(.*?\))?!?:\s*", m)
            w = mm.group(1) if mm else (re.findall(r"[A-Za-z]+", m) or [""])[0]
            if w: words[w.lower()] += 1
        ds_ = sorted(days)
        gap = {"days": 0}
        for a_, b_ in zip(ds_, ds_[1:]):
            g_ = (date.fromisoformat(b_) - date.fromisoformat(a_)).days - 1
            if g_ > gap["days"]:
                back = next((c for t, c in rows if t.date().isoformat() == b_), None)
                gap = {"days": g_, "from": a_, "to": b_, "repo": (back or {}).get("repo"), "msg": (back or {}).get("msg")}
        tot_lines = sum(c["add"] + c["del"] for _, c in rows) or 1
        out[str(y)] = {
            "repos_started": len(started),
            "repos_finished": sum(1 for r in started if rc[r] >= 10),
            "repos_graveyard": sum(1 for r in started if rc[r] <= 2),
            "top_started": max(((r, rc[r]) for r in started), key=lambda t: t[1], default=None),
            "msg_words": words.most_common(5), "msg_avg": (sum(len(m) for m in msgs) / len(msgs)) if msgs else 0,
            "msg_fix": sum(1 for m in msgs if re.search(r"\bfix", m, re.I)),
            "msg_oops": sum(1 for m in msgs if re.search(r"\b(wip|oops|typo|tmp|temp|again)\b", m, re.I)),
            "gap": gap,
            "vibe_lines": sum(c["add"] + c["del"] for _, c in rows if c.get("claude")),
            "vibe_pct": sum(c["add"] + c["del"] for _, c in rows if c.get("claude")) / tot_lines * 100,
            "commits": sum(v[0] for v in days.values()), "add": add, "del": dele,
            "active_days": len(days), "vibe_days": sum(1 for v in days.values() if v[1] + v[2] >= vibe),
            "longest_streak": best, "months": months, "hours": hours,
            "busiest": {"date": busiest[0], "commits": busiest[1][0], "add": busiest[1][1], "del": busiest[1][2]},
            "repos": len(repos), "top_repos": [{"name": k, "commits": v[0], "lines": v[1] + v[2]} for k, v in top_repos],
            "langs": flangs.most_common(12), "cats": dict(cats),
            "claude_commits": sum(1 for _, c in rows if c.get("claude")),
            "bulk_skipped": [{"repo": c["repo"], "lines": c["add"] + c["del"]} for _, c in skipped],
        }
    return out


def insights(cur, prev, year):
    L, P = dict(cur["langs"]), dict(prev["langs"])
    # use full counters (top-12 only is stored, fine for insight purposes)
    out = []
    new = sorted(((k, v) for k, v in L.items() if v >= 1500 and P.get(k, 0) < 100), key=lambda kv: -kv[1])
    for k, v in new[:2]:
        out.append({"icon": "new", "kicker": "New in your toolbox", "title": k,
                    "body": f"You wrote almost no {k} in {year-1}. This year: {v:,} lines.", "lang": k, "score": v})
    grow = sorted(((k, v / max(1, P[k]), v, P[k]) for k, v in L.items() if P.get(k, 0) >= 200 and v >= 3 * P[k] and v >= 1500), key=lambda t: -t[1])
    for k, r, v, pv in grow[:2]:
        out.append({"icon": "grow", "kicker": "Levelled up", "title": f"{k} ×{r:.0f}",
                    "body": f"{pv:,} lines in {year-1} → {v:,} in {year}.", "lang": k, "score": v})
    gone = sorted(((k, v) for k, v in P.items() if v >= 3000 and L.get(k, 0) < 0.1 * v), key=lambda kv: -kv[1])
    for k, v in gone[:1]:
        out.append({"icon": "gone", "kicker": "Moved on from", "title": k,
                    "body": f"{v:,} lines in {year-1}, barely any in {year}.", "lang": k, "score": v // 2})
    for c, label in (("tests", "tests"), ("docker", "Docker"), ("ci", "CI/CD pipelines")):
        if prev["cats"].get(c, 0) == 0 and cur["cats"].get(c, 0) > 50:
            out.append({"icon": "first", "kicker": "First time", "title": f"You shipped {label}",
                        "body": f"{cur['cats'][c]:,} lines of {label} this year, none in {year-1}.", "score": 1000})
    tl, pl = (cur["langs"] or [["?", 0]])[0], (prev["langs"] or [["?", 0]])[0]
    poly = sum(1 for v in L.values() if v >= 500)
    pp = sum(1 for v in P.values() if v >= 500)
    out.sort(key=lambda i: -i.get("score", 0))
    if poly >= pp:
        out.append({"icon": "poly", "kicker": "Polyglot score", "title": f"{poly} languages", "body": f"{poly} languages with 500+ lines in {year} vs {pp} in {year-1}."})
    else:
        out.append({"icon": "focus", "kicker": "Sharper focus", "title": f"{pp} → {poly} languages", "body": f"You narrowed down: {tl[0]} is {round(tl[1] / max(1, sum(L.values())) * 100)}% of everything you wrote."})
    return out[:5]


ARCH = {
    "Night Owl Shipper": "Your best commits land when everyone else is asleep.",
    "Refactor Monk": "You delete almost as much as you write. Respect.",
    "Burn Rate Baron": "You treat tokens like a startup treats runway.",
    "Terminal Goblin": "Most of Claude's work for you happens in a shell. It's fine, we're all goblins.",
    "Vibe Surge": "More 2,000-line days than last year. The trend is the flex.",
    "Browser Puppeteer": "You hand Claude a real browser and let it drive.",
    "Steady Shipper": "Quietly consistent. Ships more than it talks.",
    "Polyglot": "Your stack has range, and it keeps growing.",
    "Sprint Demon": "A few absurd days account for most of your output.",
    "Autopilot Pilot": "You set the destination; Claude flies the plane.",
}


def derive(claude, gh, year):
    cur, prev = gh[str(year)], gh[str(year - 1)]
    tot = claude["totals"]
    days_active = len(claude["by_day"])
    hours = [claude["hours"][str(h)] for h in range(24)]
    night = sum(hours[h] for h in list(range(22, 24)) + list(range(0, 5)))
    prompts = max(1, sum(hours))
    tools = dict(claude["tools"])
    mcp = sum(c for _, c in claude["mcp"])
    ntools = max(1, sum(tools.values()) + mcp)
    lines = cur["add"] + cur["del"]
    day_lines = sorted(((d_[1] + d_[2]) for d_ in [[0, 0, 0]]), reverse=True)  # placeholder
    clamp = lambda v: max(0.0, min(1.0, v))
    top3 = sum(sorted(cur["months"], reverse=True)[:1]) / max(1, sum(cur["months"]))
    polys = sum(1 for _, v in cur["langs"] if v >= 500)
    score = {
        "Night Owl Shipper": clamp(night / prompts / 0.5),
        "Refactor Monk": clamp(cur["del"] / max(1, cur["add"]) / 0.5),
        "Burn Rate Baron": clamp(tot["cost"] / max(1, days_active) / 30),
        "Terminal Goblin": clamp(tools.get("Bash", 0) / ntools / 0.8),
        "Vibe Surge": clamp((cur["vibe_days"] / max(1, prev["vibe_days"]) - 1) / 0.8),
        "Browser Puppeteer": clamp(sum(c for n_, c in claude["mcp"] if "chrome" in n_) / ntools / 0.25),
        "Steady Shipper": clamp(cur["longest_streak"] / 25),
        "Polyglot": clamp(polys / 10),
        "Sprint Demon": clamp((top3 - 0.1) / 0.35),
        "Autopilot Pilot": clamp(ntools / prompts / 20),
    }
    ranked = sorted(score.items(), key=lambda kv: -kv[1])
    top = ranked[0][0]
    return {"archetype": {"name": top, "blurb": ARCH[top]},
            "arche_ranked": [{"name": k_, "score": round(v_ * 100)} for k_, v_ in ranked[:4]],
            "night_share": night / prompts, "lines": lines,
            "tool_calls": ntools, "tools_per_prompt": ntools / prompts,
            "cost_per_kline": tot["cost"] / max(1, lines) * 1000}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2026)
    ap.add_argument("--bulk", type=int, default=20000, help="exclude single commits above this many changed lines")
    ap.add_argument("--vibe", type=int, default=2000, help="lines/day threshold for a 'big ship' day")
    ap.add_argument("--data", default=os.path.join(ROOT, "data"))
    ap.add_argument("--out", default=os.path.join(ROOT, "out", "shipped.html"))
    a = ap.parse_args()
    claude = json.load(open(os.path.join(a.data, "claude.json")))
    g = json.load(open(os.path.join(a.data, "github.json")))
    gh = github_stats(g, a.year, a.bulk, a.vibe)
    data = {"year": a.year, "login": g["login"], "vibe": a.vibe, "bulk": a.bulk, "claude": claude, "gh": gh,
            "contrib": {y: {**{k: v for k, v in c.items() if k != "contributionCalendar"}, "contributionCalendar": {"totalContributions": c["contributionCalendar"]["totalContributions"]}} for y, c in g["contrib"].items()},
            "derived": derive(claude, gh, a.year),
            "insights": insights(gh[str(a.year)], gh[str(a.year - 1)], a.year),
            "cal": {y: [[d["contributionCount"] for d in w["contributionDays"]] for w in c["contributionCalendar"]["weeks"]] for y, c in g["contrib"].items()}}
    html = open(os.path.join(HERE, "template.html")).read().replace("__DATA__", json.dumps(data))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    open(a.out, "w").write(html)
    json.dump(data, open(os.path.join(a.data, "stats.json"), "w"), indent=1)
    print("wrote", a.out)


main()
