#!/usr/bin/env python3
"""Collect GitHub commit stats for the authenticated `gh` user (public + private repos).

Output: JSON with per-commit rows (repo, date, additions, deletions) for the
requested years, plus per-repo metadata and contribution counts.

Usage: collect_github.py [--year 2026] [--out github.json]
"""
import argparse, json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor


def gql(query, **vars):
    args = ["gh", "api", "graphql", "-f", f"query={query}"]
    for k, v in vars.items():
        args += ["-f", f"{k}={v}"]
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip())
    return json.loads(r.stdout)["data"]


def viewer():
    return gql("query{viewer{login id}}")["viewer"]


def list_repos():
    repos, cursor = [], ""
    while True:
        q = """query($c:String){viewer{repositories(first:100,after:$c,
          affiliations:[OWNER,COLLABORATOR,ORGANIZATION_MEMBER],
          ownerAffiliations:[OWNER,COLLABORATOR,ORGANIZATION_MEMBER]){
          pageInfo{hasNextPage endCursor}
          nodes{nameWithOwner isPrivate isFork createdAt primaryLanguage{name}
                defaultBranchRef{name}}}}}"""
        d = gql(q, **({"c": cursor} if cursor else {}))["viewer"]["repositories"]
        repos += d["nodes"]
        if not d["pageInfo"]["hasNextPage"]:
            return repos
        cursor = d["pageInfo"]["endCursor"]


def repo_commits(repo, uid, since, until):
    owner, name = repo["nameWithOwner"].split("/")
    rows, cursor = [], ""
    while True:
        q = """query($o:String!,$n:String!,$uid:ID!,$s:GitTimestamp!,$u:GitTimestamp!,$c:String){
          repository(owner:$o,name:$n){defaultBranchRef{target{... on Commit{
            history(first:100,after:$c,since:$s,until:$u,author:{id:$uid}){
              pageInfo{hasNextPage endCursor}
              nodes{oid committedDate additions deletions changedFilesIfAvailable messageHeadline messageBody}}}}}}}"""
        v = dict(o=owner, n=name, uid=uid, s=since, u=until)
        if cursor:
            v["c"] = cursor
        try:
            ref = gql(q, **v)["repository"]["defaultBranchRef"]
        except RuntimeError as e:
            print(f"  skip {repo['nameWithOwner']}: {e}", file=sys.stderr)
            return rows
        if not ref:
            return rows
        h = ref["target"]["history"]
        rows += h["nodes"]
        if not h["pageInfo"]["hasNextPage"]:
            return rows
        cursor = h["pageInfo"]["endCursor"]



EXT = {"py":"Python","js":"JavaScript","jsx":"JavaScript","mjs":"JavaScript","cjs":"JavaScript","ts":"TypeScript","tsx":"TypeScript",
 "go":"Go","rs":"Rust","c":"C","h":"C","cpp":"C++","cc":"C++","hpp":"C++","cu":"CUDA","java":"Java","kt":"Kotlin","swift":"Swift","rb":"Ruby",
 "php":"PHP","cs":"C#","html":"HTML","css":"CSS","scss":"CSS","sass":"CSS","sql":"SQL","sh":"Shell","bash":"Shell","zsh":"Shell",
 "md":"Markdown","mdx":"Markdown","yml":"YAML","yaml":"YAML","tf":"Terraform","dart":"Dart","lua":"Lua","vue":"Vue","svelte":"Svelte",
 "glsl":"GLSL","vert":"GLSL","frag":"GLSL","v":"Verilog","vhd":"VHDL","asm":"Assembly","s":"Assembly","m":"MATLAB","r":"R","scala":"Scala",
 "ex":"Elixir","zig":"Zig","toml":"TOML","prisma":"Prisma","proto":"Protobuf","graphql":"GraphQL","ino":"Arduino","jl":"Julia","hs":"Haskell"}
SKIP = re.compile(r"(^|/)(node_modules|dist|build|vendor|\.next|__pycache__|venv|\.venv|coverage)/|(-lock\.|\.lock$|lock\.json$|\.lock\.|go\.sum$|\.min\.)", re.I)


def classify(path):
    """-> (language or None, categories set)"""
    if SKIP.search(path):
        return None, set()
    base = os.path.basename(path)
    cats = set()
    low = path.lower()
    if re.search(r"(^|/)(tests?|__tests__|spec)/|\.(test|spec)\.|(^|/)test_", low):
        cats.add("tests")
    if base.lower().startswith("dockerfile") or "docker-compose" in low or base == ".dockerignore":
        cats.add("docker")
    if ".github/workflows/" in low or ".gitlab-ci" in low:
        cats.add("ci")
    if base.lower().startswith("dockerfile"):
        return "Docker", cats
    return EXT.get(base.rsplit(".", 1)[-1].lower()) if "." in base else None, cats


def commit_files(repo, sha):
    r = subprocess.run(["gh", "api", f"repos/{repo}/commits/{sha}", "--jq", "[.files[]?|[.filename,.additions,.deletions]]"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return None
    langs, cats = {}, {}
    for fn, a, d in json.loads(r.stdout or "[]"):
        lang, cs = classify(fn)
        if lang:
            langs[lang] = langs.get(lang, 0) + a + d
        for c in cs:
            cats[c] = cats.get(c, 0) + a + d
    return {"langs": langs, "cats": cats}


def enrich(commits, bulk, cache_path):
    cache = json.load(open(cache_path)) if os.path.exists(cache_path) else {}
    todo = [c for c in commits if c["sha"] not in cache and c["add"] + c["del"] <= bulk]
    print(f"fetching file details for {len(todo)} commits ({len(cache)} cached)", file=sys.stderr)
    with ThreadPoolExecutor(8) as ex:
        for c, res in zip(todo, ex.map(lambda c: commit_files(c["repo"], c["sha"]), todo)):
            if res is not None:
                cache[c["sha"]] = res
    json.dump(cache, open(cache_path, "w"))
    for c in commits:
        c.update(cache.get(c["sha"], {"langs": {}, "cats": {}}))


def contributions(year):
    q = """query($f:DateTime!,$t:DateTime!){viewer{contributionsCollection(from:$f,to:$t){
      totalCommitContributions totalPullRequestContributions totalPullRequestReviewContributions
      totalIssueContributions restrictedContributionsCount
      contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""
    return gql(q, f=f"{year}-01-01T00:00:00Z", t=f"{year}-12-31T23:59:59Z")["viewer"]["contributionsCollection"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2026)
    ap.add_argument("--out", default="github.json")
    ap.add_argument("--bulk", type=int, default=20000)
    a = ap.parse_args()
    years = [a.year - 1, a.year]
    me = viewer()
    repos = list_repos()
    print(f"{me['login']}: scanning {len(repos)} repos for {years}", file=sys.stderr)
    since, until = f"{years[0]}-01-01T00:00:00Z", f"{years[1]}-12-31T23:59:59Z"
    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(lambda r: repo_commits(r, me["id"], since, until), repos))
    commits = []
    for r, rows in zip(repos, results):
        for c in rows:
            commits.append({
                "repo": r["nameWithOwner"], "created": r["createdAt"], "private": r["isPrivate"], "lang": (r["primaryLanguage"] or {}).get("name"),
                "sha": c["oid"], "date": c["committedDate"], "add": c["additions"], "del": c["deletions"],
                "files": c["changedFilesIfAvailable"], "msg": c["messageHeadline"][:80],
                "claude": bool(re.search(r"co-authored-by:\s*claude|generated with \[?claude", (c["messageBody"] or "") + c["messageHeadline"], re.I)),
            })
    enrich(commits, a.bulk, os.path.join(os.path.dirname(os.path.abspath(a.out)), "commit_cache.json"))
    out = {"login": me["login"], "years": years, "commits": commits,
           "contrib": {str(y): contributions(y) for y in years}}
    json.dump(out, open(a.out, "w"))
    print(f"{len(commits)} commits -> {a.out}", file=sys.stderr)


main()
