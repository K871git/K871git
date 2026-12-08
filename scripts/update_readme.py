#!/usr/bin/env python3
"""
Fetch live GitHub stats via GraphQL API and update SVG assets.

Runs in GitHub Actions daily. Updates:
  assets/stats.svg    — commit count + years experience cards
  assets/terminal.svg — commit count in the terminal output line
"""

import os
import re
import json
import urllib.request
from datetime import date

GITHUB_TOKEN = os.environ["GITHUB_TOKEN"]
USERNAME = "K871git"

# First commit on GitHub
GITHUB_START = date(2023, 2, 4)
# Professional role at Biz Secure Labs
JOB_START = date(2024, 6, 1)


# ── GitHub API ────────────────────────────────────────────────────────────────

def graphql(query: str, variables: dict = None) -> dict:
    payload = json.dumps({"query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {GITHUB_TOKEN}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req) as resp:
        result = json.loads(resp.read())
    if "errors" in result:
        raise RuntimeError(json.dumps(result["errors"], indent=2))
    return result["data"]


CONTRIBUTIONS_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      restrictedContributionsCount
    }
  }
}
"""


def total_commits_since(start: date) -> int:
    """
    Sum commit contributions from start → today using 1-year segments
    (GitHub API enforces a 1-year max per contributionsCollection call).
    Both public and private (restrictedContributionsCount) commits are included.
    """
    today = date.today()
    total = 0
    cursor = start

    while cursor < today:
        end = min(date(cursor.year + 1, cursor.month, cursor.day), today)
        data = graphql(CONTRIBUTIONS_QUERY, {
            "login": USERNAME,
            "from": cursor.isoformat() + "T00:00:00Z",
            "to":   end.isoformat()   + "T23:59:59Z",
        })
        cc = data["user"]["contributionsCollection"]
        total += cc["totalCommitContributions"] + cc["restrictedContributionsCount"]
        cursor = end

    return total


# ── Formatting ────────────────────────────────────────────────────────────────

def format_commits(n: int) -> str:
    """Round down to a clean number and append '+' (e.g. 1537 → '1500+')."""
    if n >= 1000:
        return f"{(n // 100) * 100}+"
    elif n >= 100:
        return f"{(n // 50) * 50}+"
    else:
        return f"{n}+"


def years_since(start: date) -> str:
    """Return whole years elapsed as '2+', '3+', etc."""
    years = int((date.today() - start).days / 365.25)
    return f"{years}+"


def font_size_for(text: str, base: int = 32) -> int:
    """Shrink font for longer strings so they stay inside the 180 px card."""
    n = len(text)
    if n <= 3:
        return base
    elif n <= 5:
        return 24
    else:
        return 18


# ── SVG updaters ──────────────────────────────────────────────────────────────

def update_stats_svg(commit_str: str, exp_str: str) -> None:
    path = "assets/stats.svg"
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    commit_fs = font_size_for(commit_str)
    exp_fs    = font_size_for(exp_str)

    # Card 2: replace font-size value AND the visible number
    content = re.sub(
        r"(<!-- Card 2: Commits -->.*?font-size=\")\d+(\" font-weight=\"bold\">)[^<]*(</text>)",
        rf"\g<1>{commit_fs}\g<2>{commit_str}\g<3>",
        content,
        flags=re.DOTALL,
    )

    # Card 3: replace font-size value AND the years text
    content = re.sub(
        r"(<!-- Card 3: Years -->.*?font-size=\")\d+(\" font-weight=\"bold\">)[^<]*(</text>)",
        rf"\g<1>{exp_fs}\g<2>{exp_str}\g<3>",
        content,
        flags=re.DOTALL,
    )

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"  stats.svg  → commits={commit_str}, experience={exp_str}")


def update_terminal_svg(commit_str: str) -> None:
    path = "assets/terminal.svg"
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # e.g. "# 3 products · 421+ commits" → "# 3 products · 1500+ commits"
    content = re.sub(
        r"# 3 products · \S+ commits",
        f"# 3 products · {commit_str} commits",
        content,
    )

    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"  terminal.svg → commits={commit_str}")


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    today = date.today()
    print(f"Fetching GitHub stats for @{USERNAME} (run date: {today})")

    commits    = total_commits_since(GITHUB_START)
    commit_str = format_commits(commits)
    exp_str    = years_since(JOB_START)

    print(f"  raw commits : {commits}")
    print(f"  formatted   : {commit_str}")
    print(f"  experience  : {exp_str}")
    print("Updating SVG assets...")

    update_stats_svg(commit_str, exp_str)
    update_terminal_svg(commit_str)

    print("Done.")
