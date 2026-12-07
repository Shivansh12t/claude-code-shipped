---
name: claude-code-shipped
description: 'Claude Code Shipped: a Spotify-style year-in-review of your GitHub commits and Claude Code usage. Run it yourself with /claude-code-shipped [year]; it opens a self-contained HTML story with a shareable card.'
disable-model-invocation: true
argument-hint: '[year] [--no-open] [--bulk N] [--vibe N]'
---

# Claude Code Shipped

Builds a phone-format, story-style recap (about 20 screens plus a shareable card) combining:

- **GitHub** (via `gh`): lines added/deleted, commits, big-ship days, streaks, true language mix from per-file data, repo graveyard vs finishers, commit-message personality, longest gap and comeback, vibe-coded share (commits with a Claude co-author trailer), year-over-year insights.
- **Claude Code** (local `~/.claude/projects` logs): API-equivalent dollar burn at list prices, tokens, prompt-cache savings, models, top projects by cost, marathon session, tools and skills used, prompting style, autopilot ratio.

Everything runs on the user's machine. The output is one HTML file with no network calls.

## Steps

1. **Check prerequisites.** `python3` (3.9+) and the GitHub CLI logged in: `gh auth status`. If `gh` is missing or logged out, tell the user to install it from https://cli.github.com and run `gh auth login`, then stop. Never ask for or handle tokens yourself.
2. **Pick the year.** Use the year in `$ARGUMENTS` if given, otherwise the current year. The recap compares it with the year before.
3. **Run the pipeline** from the user's current directory:
   ```sh
   python3 <path-to-this-skill-folder>/scripts/run.py --year <year>
   ```
   `<path-to-this-skill-folder>` is the directory that contains this SKILL.md (Claude Code also exposes it as `${CLAUDE_SKILL_DIR}`). The script works the same under any agent harness. Output goes to `./claude-code-shipped-<year>/` (`shipped.html` plus `data/`). The first run fetches per-commit file details and can take several minutes for many repos; later runs reuse `data/commit_cache.json`. Use a long timeout or run it in the background.
4. **Report what you found.** Read `claude-code-shipped-<year>/data/stats.json` and give the user a short summary: lines shipped and change vs last year, big-ship days, top languages, burn rate, archetype, and the top personalised insight. Then tell them the file path.
5. **Mention how to share.** On the last screen they can choose a card style (Aurora, Ticket, Poster, Terminal) and export a Story 9:16 or Feed 4:5 PNG. Pressing `P` in the story masks private repo and project names.

## Options

| Flag | Default | Meaning |
|---|---|---|
| `--year` | current year | Year to recap (compared with the previous year) |
| `--out` | `./claude-code-shipped-<year>` | Output folder |
| `--bulk` | 20000 | Ignore single commits above this many changed lines (vendored dirs, data dumps) |
| `--vibe` | 2000 | Lines per day that count as a big-ship day |
| `--no-open` | off | Do not open the browser |
| `--skip-github` / `--skip-claude` | off | Reuse existing collected data |

## Caveats to tell the user

- **Only Claude Code logs are read** (`~/.claude/projects`, override with `--claude-root`). If there are none, for example when running under another harness, the Claude-only screens are hidden and the GitHub recap still works in full.
- **Claude Code data only goes back as far as the local logs.** Claude Code deletes old logs, so a recap may cover only part of the year. The story says so.
- **Dollar figures are estimates**: token counts priced at published list prices, not what the user actually paid (subscriptions differ).
- **"Vibe-coded" counts only commits with a Claude co-author trailer**, so it is a lower bound.
- Per-language totals skip lockfiles, JSON, notebooks and vendored directories.
- Prompt text is never stored; only counts and lengths are computed.

## Privacy

GitHub is read through the user's own `gh` login with read-only queries. Claude logs are read locally. Nothing is uploaded. Before the user posts a screenshot, remind them that repo and project names appear on some screens unless masked with `P`.
