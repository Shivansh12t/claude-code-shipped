# Claude Code Shipped

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-skill-orange)](https://claude.com/claude-code)
[![Runs locally](https://img.shields.io/badge/runs-100%25%20locally-green)](#privacy)

> A year-in-review for developers who code with Claude. Your GitHub commits and your Claude Code usage, turned into a swipeable story and a shareable card.

**Claude Code Shipped** reads your GitHub history (private repos included, through the `gh` CLI) and your local Claude Code logs, then generates a phone-format recap: lines shipped, your real language mix, API-dollar burn rate, how much you vibe coded compared with last year, and personalised insights like "you wrote 15x more Go than last year".

Everything runs on your machine. The result is a single HTML file.

## What you get

**GitHub side**
- Lines added and deleted, commits, repos touched, best streak, year-over-year change
- **Big-ship days** (2,000+ lines in a day, configurable) this year vs last year
- True **language distribution** from per-file diffs, not repo metadata
- Contribution heatmap, busiest day and month, golden hour
- Repo graveyard vs finishers, commit-message personality, longest gap and comeback
- **Vibe-coded share**: percent of lines in commits Claude co-authored

**Claude Code side**
- **Burn rate**: API-equivalent dollars at list prices, tokens, prompt-cache savings
- Top projects by spend, model mix, marathon session
- Tools and skills you lean on, autopilot ratio (tool calls per prompt)
- How you talk to Claude: prompt length, please and thanks counts, interruptions

**Personalised insights and archetype**
- "Levelled up Go x15", "moved on from C", "sharper focus: 12 to 7 languages", first tests, first CI
- An archetype with match scores, such as Night Owl Shipper or Terminal Goblin

**Share cards**
- Four styles: Aurora, Ticket, Poster, Terminal
- Export PNG as Story 9:16 or Feed 4:5, or use the native share sheet on mobile
- Press `P` to mask private repo and project names before you screenshot

## Installation

### Option A: Plugin marketplace (recommended)

```
/plugin marketplace add Shivansh12t/claude-code-shipped
/plugin install claude-code-shipped@claude-code-shipped
```

### Option B: Manual clone

```sh
git clone https://github.com/Shivansh12t/claude-code-shipped ~/.claude/skills/claude-code-shipped
```

### Other agents (GitHub Copilot, Codex, Cursor, Gemini CLI and more)

`SKILL.md` follows the open Agent Skills format, so any agent that loads skills can use it. Clone the repo into that agent's skills folder (for example `.github/skills/claude-code-shipped` for Copilot; check your agent's docs for the exact path) and ask it to run the skill. The folder name must match the skill name, `claude-code-shipped`.

You don't need an agent at all: `python3 scripts/run.py --year 2026` does everything.

The GitHub half works anywhere. The Claude half reads Claude Code's logs only; if they aren't on the machine, those screens are skipped and you get the GitHub recap.

### Prerequisites

- Python 3.9 or newer
- [GitHub CLI](https://cli.github.com) logged in: `gh auth login`
- Optional: Claude Code history in `~/.claude/projects` for the spend and usage screens

## Usage

Inside Claude Code (the skill only runs when you call it; Claude won't trigger it on its own):

```
/claude-code-shipped
/claude-code-shipped 2026
```

Or run it directly, with no Claude session needed:

```sh
python3 ~/.claude/skills/claude-code-shipped/scripts/run.py --year 2026
```

It writes `./claude-code-shipped-2026/shipped.html` and opens it. Use arrow keys, taps or swipes to move through the story. The first run fetches per-commit file details and can take a few minutes; later runs reuse a local cache.

| Flag | Default | Meaning |
|---|---|---|
| `--year` | current year | Year to recap, compared with the year before |
| `--out` | `./claude-code-shipped-<year>` | Output folder |
| `--bulk` | `20000` | Ignore single commits above this many changed lines (vendored folders, data dumps) |
| `--vibe` | `2000` | Lines per day that count as a big-ship day |
| `--no-open` | off | Don't open the browser |
| `--skip-github`, `--skip-claude` | off | Reuse existing collected data |

## How the numbers work

- **Dollars** are token counts priced at Anthropic's published list prices, deduplicated per API request. They estimate API-equivalent spend, not your subscription bill.
- **Claude Code retention**: Claude Code prunes old logs, so the Claude screens may cover only part of the year. The story says which dates it covers. GitHub always covers the full year.
- **Vibe-coded** counts commits with a Claude co-author trailer, so it is a lower bound.
- **Languages** come from file extensions in each commit's diff. Lockfiles, JSON, notebooks, `node_modules`, `dist` and similar are excluded.

## Privacy

- GitHub is read with your own `gh` login using read-only queries.
- Claude logs are read from disk and never uploaded. Prompt text is not stored, only counts and lengths.
- `shipped.html` makes no network requests.
- Raw data stays in the output folder. Repo and project names appear on some screens, so press `P` to mask them before sharing a screenshot.

## Project layout

```
SKILL.md                 skill definition (/claude-code-shipped)
scripts/run.py           one-command pipeline
scripts/collect_github.py  commits, per-file languages, contribution calendar via gh
scripts/collect_claude.py  cost, tokens, tools, sessions from ~/.claude logs
scripts/build.py         stats, insights, archetype; inlines data into the template
scripts/template.html    the story UI and share cards
```

## FAQ

**Is this affiliated with Spotify or Anthropic?** No. It is an independent open-source project. "Wrapped" is Spotify's trademark, which is why this is called Shipped.

**Does it work without Claude Code history?** Yes, the GitHub screens still work; Claude screens will be sparse.

**Does it work with GitHub Enterprise or orgs?** It uses whatever account `gh` is logged in to, including org repos you can read.

## License

MIT, see [LICENSE](LICENSE).
