#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = os.environ.get("GITHUB_USERNAME", "Subrat1920")
TOKEN = os.environ.get("GITHUB_TOKEN")
OUT = Path("assets/profile")
API = "https://api.github.com"


def api_get(path: str):
    url = path if path.startswith("https://") else API + path
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "profile-analytics-generator",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def svg_start(width: int, height: int, title: str, subtitle: str = "") -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0d1117"/><stop offset="1" stop-color="#161b22"/></linearGradient></defs>
<rect width="100%" height="100%" rx="14" fill="url(#bg)" stroke="#30363d"/>
<g font-family="Segoe UI,Arial,sans-serif" fill="#e6edf3">
<text x="24" y="34" font-size="18" font-weight="700">{escape(title)}</text>
<text x="24" y="55" font-size="11" fill="#8b949e">{escape(subtitle)}</text>
'''


def svg_end() -> str:
    return "</g></svg>"


def get_repositories():
    repos = api_get(f"/users/{USERNAME}/repos?type=owner&per_page=100&sort=updated")
    return [r for r in repos if not r.get("fork") and not r.get("archived")]


def make_languages(repos):
    totals = Counter()
    for repo in repos:
        try:
            totals.update(api_get(repo["languages_url"]))
        except (urllib.error.URLError, KeyError, ValueError):
            continue
    total = sum(totals.values())
    items = totals.most_common(8)
    colors = ["#3572A5", "#f1e05a", "#e34c26", "#563d7c", "#2b7489", "#178600", "#4F5D95", "#dea584"]
    svg = [svg_start(520, 230, "Most Used Languages", f"Based on {len(repos)} non-fork public repositories")]
    if not items or not total:
        svg.append('<text x="24" y="105" font-size="13" fill="#8b949e">No public language data available yet.</text>')
    else:
        cursor, y, bar_w = 24, 82, 472
        for i, (name, count) in enumerate(items):
            w = bar_w * count / total
            svg.append(f'<rect x="{cursor:.1f}" y="{y}" width="{max(w, 1):.1f}" height="12" fill="{colors[i % len(colors)]}"/>')
            cursor += w
        for i, (name, count) in enumerate(items):
            col, row = i % 2, i // 2
            px, py = 28 + col * 240, 125 + row * 25
            pct = count * 100 / total
            svg.append(f'<circle cx="{px}" cy="{py - 4}" r="5" fill="{colors[i % len(colors)]}"/>')
            svg.append(f'<text x="{px + 13}" y="{py}" font-size="12">{escape(name)}</text>')
            svg.append(f'<text x="{px + 210}" y="{py}" text-anchor="end" font-size="11" fill="#8b949e">{pct:.1f}%</text>')
    svg.append(svg_end())
    (OUT / "top-languages.svg").write_text("\n".join(svg), encoding="utf-8")


def make_stats(repos):
    profile = api_get(f"/users/{USERNAME}")
    stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
    forks = sum(int(r.get("forks_count", 0)) for r in repos)
    values = [
        ("Public repositories", profile.get("public_repos", 0)),
        ("Followers", profile.get("followers", 0)),
        ("Following", profile.get("following", 0)),
        ("Stars earned", stars),
        ("Forks", forks),
        ("Public gists", profile.get("public_gists", 0)),
    ]
    positions = [(28, 105), (198, 105), (368, 105), (28, 155), (198, 155), (368, 155)]
    svg = [svg_start(520, 190, f"{USERNAME}'s GitHub Stats", "Live public-account metrics · refreshed by GitHub Actions")]
    for (label, value), (x, y) in zip(values, positions):
        svg.append(f'<text x="{x}" y="{y}" font-size="20" font-weight="700">{int(value):,}</text>')
        svg.append(f'<text x="{x}" y="{y + 17}" font-size="10" fill="#8b949e">{escape(label)}</text>')
    svg.append(svg_end())
    (OUT / "github-stats.svg").write_text("\n".join(svg), encoding="utf-8")


def make_activity(repos):
    start = datetime.now(timezone.utc) - timedelta(days=364)
    counts = Counter()
    for repo in repos:
        try:
            commits = api_get(
                f"/repos/{USERNAME}/{repo['name']}/commits?"
                + urllib.parse.urlencode({"since": start.isoformat(), "per_page": 100})
            )
            for commit in commits:
                date = commit.get("commit", {}).get("author", {}).get("date")
                if date:
                    day = datetime.fromisoformat(date.replace("Z", "+00:00")).date().isoformat()
                    counts[day] += 1
        except (urllib.error.URLError, KeyError, ValueError):
            continue

    width, height = 760, 190
    svg = [svg_start(width, height, "Contribution Activity", "Daily commits across public repositories · last 12 months")]
    max_count = max(counts.values(), default=0)
    colors = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
    first = start.date()
    first -= timedelta(days=(first.weekday() + 1) % 7)
    today = datetime.now(timezone.utc).date()
    for col in range(53):
        for row in range(7):
            day = first + timedelta(days=col * 7 + row)
            if day > today:
                continue
            value = counts.get(day.isoformat(), 0)
            level = 0 if value == 0 else min(4, 1 + int(4 * value / max(max_count, 1)))
            x, y = 24 + col * 13, 78 + row * 13
            svg.append(f'<rect x="{x}" y="{y}" width="9" height="9" rx="2" fill="{colors[level]}"><title>{day.isoformat()}: {value} commits</title></rect>')
    total = sum(counts.values())
    svg.append(f'<text x="24" y="177" font-size="11" fill="#8b949e">{total:,} commits counted · Green indicates more activity</text>')
    svg.append(svg_end())
    (OUT / "activity-graph.svg").write_text("\n".join(svg), encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    repos = get_repositories()
    make_languages(repos)
    make_stats(repos)
    make_activity(repos)


if __name__ == "__main__":
    main()
