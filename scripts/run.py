#!/usr/bin/env python3
"""One command: collect GitHub + Claude Code stats, build the recap, open it.

Usage: run.py [--year 2026] [--out ./claude-code-shipped-2026] [--bulk 20000] [--vibe 2000]
              [--no-open] [--skip-github] [--skip-claude]

Everything is written under --out (raw data, commit cache, shipped.html).
Nothing leaves your machine except read-only GitHub API calls made through `gh`.
"""
import argparse, os, shutil, subprocess, sys, webbrowser
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))


def step(msg):
    print(f"\n==> {msg}", flush=True)


def run(script, *args):
    r = subprocess.run([sys.executable, os.path.join(HERE, script), *map(str, args)])
    if r.returncode != 0:
        sys.exit(f"{script} failed (exit {r.returncode})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=date.today().year)
    ap.add_argument("--out", default=None, help="output folder (default ./claude-code-shipped-<year>)")
    ap.add_argument("--bulk", type=int, default=20000, help="ignore single commits above this many changed lines (vendored dirs, data dumps)")
    ap.add_argument("--vibe", type=int, default=2000, help="lines/day that count as a big-ship day")
    ap.add_argument("--claude-root", default=os.path.expanduser("~/.claude/projects"), help="Claude Code log folder")
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--skip-github", action="store_true", help="reuse existing github.json")
    ap.add_argument("--skip-claude", action="store_true", help="reuse existing claude.json")
    a = ap.parse_args()

    out = os.path.abspath(a.out or f"claude-code-shipped-{a.year}")
    data = os.path.join(out, "data")
    os.makedirs(data, exist_ok=True)

    if not a.skip_github:
        if not shutil.which("gh"):
            sys.exit("GitHub CLI not found. Install it from https://cli.github.com and run `gh auth login`.")
        if subprocess.run(["gh", "auth", "status"], capture_output=True).returncode != 0:
            sys.exit("Not logged in to GitHub. Run `gh auth login`, then re-run.")
        step(f"Collecting GitHub commits for {a.year - 1}-{a.year} (first run is slow; results are cached)")
        run("collect_github.py", "--year", a.year, "--bulk", a.bulk, "--out", os.path.join(data, "github.json"))

    if not a.skip_claude:
        step("Reading Claude Code usage from ~/.claude/projects")
        run("collect_claude.py", "--year", a.year, "--root", a.claude_root, "--out", os.path.join(data, "claude.json"))

    step("Building your recap")
    html = os.path.join(out, "shipped.html")
    run("build.py", "--year", a.year, "--bulk", a.bulk, "--vibe", a.vibe, "--data", data, "--out", html)

    print(f"\nDone: {html}")
    if not a.no_open:
        webbrowser.open("file://" + html)


main()
