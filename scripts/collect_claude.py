#!/usr/bin/env python3
"""Aggregate Claude Code usage from local ~/.claude/projects/**/*.jsonl logs.

Computes API-equivalent dollar cost (list prices, per Anthropic pricing docs),
tokens, models, tools, skills, MCP servers, sessions, and time-of-day patterns.

Usage: collect_claude.py [--year 2026] [--out claude.json]
"""
import argparse, glob, json, os, re, collections
from datetime import datetime, timezone

# $ per million tokens: input, cache write 5m, cache write 1h, cache read, output
PRICES = {
    "claude-fable-5-2": (8, 10, 16, 0.20, 40),
    "claude-fable-5-1": (10, 12.5, 20, 0.25, 50),
    "claude-fable-5": (10, 12.5, 20, 1, 50),
    "claude-opus-5-5": (4, 5, 8, 0.20, 20),
    "claude-opus-5": (5, 6.25, 10, 0.50, 25),
    "claude-sonnet-5-5": (2, 2.5, 4, 0.10, 10),
    "claude-sonnet-5": (2, 2.5, 4, 0.20, 10),
    "claude-sonnet-4-6": (3, 3.75, 6, 0.30, 15),
    "claude-haiku-5-5": (0.10, 0.125, 0.20, 0.01, 0.50),
    "claude-haiku-4-5": (1, 1.25, 2, 0.10, 5),
}
FAST_MULT = 2.0  # fast mode: 2x on input/output (docs: Opus 5.5 $8/$40 vs $4/$20)


def price_for(model):
    if model in PRICES:
        return PRICES[model]
    for k in sorted(PRICES, key=len, reverse=True):  # prefix match for dated ids
        if model.startswith(k):
            return PRICES[k]
    return None


def cost(model, u):
    p = price_for(model)
    if not p:
        return 0.0
    cc = u.get("cache_creation") or {}
    w1h = cc.get("ephemeral_1h_input_tokens", 0)
    w5m = cc.get("ephemeral_5m_input_tokens", 0)
    if not cc:
        w5m = u.get("cache_creation_input_tokens", 0)
    c = (u.get("input_tokens", 0) * p[0] + w5m * p[1] + w1h * p[2]
         + u.get("cache_read_input_tokens", 0) * p[3] + u.get("output_tokens", 0) * p[4]) / 1e6
    if u.get("speed") == "fast":
        c *= FAST_MULT
    c += (u.get("server_tool_use") or {}).get("web_search_requests", 0) * 0.01
    return c


def nocache(model, u):
    """What the same request would cost if every input token were billed at the base rate."""
    p = price_for(model)
    if not p:
        return 0.0
    inp = u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
    return (inp * p[0] + u.get("output_tokens", 0) * p[4]) / 1e6 * (FAST_MULT if u.get("speed") == "fast" else 1)


def active_hours(stamps, gap=900):
    stamps = sorted(stamps)
    return sum(min((b - a).total_seconds(), gap) for a, b in zip(stamps, stamps[1:])) / 3600


def marathon(sess_ts, sessions, names):
    best = None
    rows = []
    for sid, ts in sess_ts.items():
        h = active_hours(ts)
        rows.append(h)
        if not best or h > best["hours"]:
            best = {"hours": h, "project": names.get(sessions[sid]["proj"], sessions[sid]["proj"]),
                    "start": min(ts).isoformat()}
    return {**(best or {}), "avg_hours": sum(rows) / len(rows) if rows else 0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2026)
    ap.add_argument("--out", default="claude.json")
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    a = ap.parse_args()

    seen = set()
    seen_blocks = set()
    by_day = collections.defaultdict(lambda: collections.Counter())
    by_model = collections.defaultdict(lambda: collections.Counter())
    by_project = collections.defaultdict(lambda: collections.Counter())
    tools, skills, mcp, agents = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    hours = collections.Counter()
    weekdays = collections.Counter()
    sessions = {}
    prompts = 0
    slash = collections.Counter()
    proj_names = {}
    sess_ts = collections.defaultdict(list)
    style = collections.Counter()
    plen = []
    stamps = []
    min_ts = max_ts = None

    for f in glob.glob(os.path.join(a.root, "*", "**", "*.jsonl"), recursive=True):
        proj = os.path.relpath(f, a.root).split(os.sep)[0]
        is_sub = "subagents" in f
        for line in open(f, errors="ignore"):
            try:
                d = json.loads(line)
            except Exception:
                continue
            ts = d.get("timestamp")
            if not ts:
                continue
            try:
                t = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
            except Exception:
                continue
            if t.year != a.year:
                continue
            min_ts = min(min_ts, t) if min_ts else t
            max_ts = max(max_ts, t) if max_ts else t
            sid = d.get("sessionId") or os.path.basename(f)
            sess_ts[sid].append(t)
            if d.get("cwd"):
                proj_names[proj] = os.path.basename(d["cwd"].rstrip("/")) or d["cwd"]
            s = sessions.setdefault(sid, {"start": t, "end": t, "proj": proj})
            s["start"], s["end"] = min(s["start"], t), max(s["end"], t)
            typ = d.get("type")
            if typ == "user" and not d.get("isSidechain") and not d.get("isMeta"):
                c = (d.get("message") or {}).get("content")
                if isinstance(c, str) or (isinstance(c, list) and any(x.get("type") == "text" for x in c if isinstance(x, dict))):
                    if not d.get("toolUseResult"):
                        prompts += 1
                        stamps.append(t)
                        txt = c if isinstance(c, str) else " ".join(x.get("text", "") for x in c if isinstance(x, dict))
                        if "Request interrupted" in txt:
                            style["interrupts"] += 1
                        elif txt.strip() and not txt.lstrip().startswith("<"):
                            plen.append(len(txt))
                            low = txt.lower()
                            style["please"] += len(re.findall(r"\b(please|pls|plz)\b", low))
                            style["thanks"] += len(re.findall(r"\b(thanks|thank you|thx|ty)\b", low))
                            style["swears"] += len(re.findall(r"\b(fuck\w*|shit\w*|damn\w*|wtf|crap\w*|stupid|idiot|bullshit)\b", low))
                            style["wow"] += len(re.findall(r"\b(awesome|amazing|perfect|great|love)\b", low))
                        mm = re.search(r"<command-name>/?([^<]+)</command-name>", txt)
                        if mm:
                            slash[mm.group(1)] += 1
                        hours[t.hour] += 1
                        weekdays[t.weekday()] += 1
                        by_day[t.date().isoformat()]["prompts"] += 1
            if typ != "assistant":
                continue
            m = d.get("message") or {}
            model, u = m.get("model"), m.get("usage")
            if not u or not model or model == "<synthetic>":
                continue
            key = (m.get("id"), d.get("requestId"))
            first_line = key not in seen
            seen.add(key)
            c = cost(model, u) if first_line else 0.0
            tok = u.get("input_tokens", 0) + u.get("output_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
            for bucket in ((by_day[t.date().isoformat()], by_model[model], by_project[proj]) if first_line else ()):
                bucket["cost"] += c
                bucket["tokens"] += tok
                bucket["out"] += u.get("output_tokens", 0)
                bucket["msgs"] += 1
                bucket["cread"] += u.get("cache_read_input_tokens", 0)
                bucket["nocache_cost"] += nocache(model, u)
            by_day[t.date().isoformat()]["cost_x"] += 0
            for blk in m.get("content") or []:
                if blk.get("type") != "tool_use" or blk.get("id") in seen_blocks:
                    continue
                seen_blocks.add(blk.get("id"))
                n, inp = blk.get("name", ""), blk.get("input") or {}
                if n == "Skill":
                    skills[inp.get("skill", "?")] += 1
                elif n == "Agent":
                    agents[inp.get("subagent_type") or "general-purpose"] += 1
                if n.startswith("mcp__"):
                    mcp[n.split("__")[1]] += 1
                else:
                    tools[n] += 1

    # active time: sum of gaps <= 15 min between any events inside a session
    active = 0.0
    evs = collections.defaultdict(list)
    for sid, s_ in sessions.items():
        pass
    tot = collections.Counter({k: 0 for k in ('cost', 'tokens', 'out', 'msgs', 'cread', 'nocache_cost')})
    for v in by_model.values():
        tot.update(v)
    out = {
        "year": a.year,
        "first": min_ts.isoformat() if min_ts else None,
        "last": max_ts.isoformat() if max_ts else None,
        "totals": dict(tot), "prompts": prompts, "sessions": len(sessions),
        "by_day": {k: dict(v) for k, v in sorted(by_day.items())},
        "by_model": {k: dict(v) for k, v in by_model.items()},
        "by_project": {k: dict(v) for k, v in by_project.items()},
        "tools": tools.most_common(), "skills": skills.most_common(), "mcp": mcp.most_common(),
        "agents": agents.most_common(),
        "hours": {str(h): hours.get(h, 0) for h in range(24)},
        "weekdays": {str(h): weekdays.get(h, 0) for h in range(7)},
        "slash": slash.most_common(),
        "proj_names": proj_names,
        "marathon": marathon(sess_ts, sessions, proj_names),
        "style": {**dict(style), "typed": len(plen), "avg_len": (sum(plen) / len(plen)) if plen else 0,
                  "short": sum(1 for x in plen if x < 60), "long": sum(1 for x in plen if x > 400),
                  "median_len": sorted(plen)[len(plen) // 2] if plen else 0},
        "active_hours": active_hours(stamps),
    }
    json.dump(out, open(a.out, "w"), indent=1)
    print(f"${tot['cost']:.2f} across {len(sessions)} sessions, {prompts} prompts -> {a.out}")


main()
