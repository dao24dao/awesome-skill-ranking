
import os
import json
import requests
from pathlib import Path
from datetime import datetime, timezone, timedelta
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
HISTORY_FILE = DATA_DIR / "history.json"
README_FILE = ROOT / "README.md"

DATA_DIR.mkdir(exist_ok=True)

TOKEN = os.getenv("GH_TOKEN", "")
HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"

QUERIES = [
    '"agent skill" in:readme',
    '"claude skill" in:readme',
    '"codex skill" in:readme',
    '"SKILL.md" in:readme',
]

def search_repositories():
    repos = {}

    for query in QUERIES:
        for page in range(1, 3):
            url = "https://api.github.com/search/repositories"
            params = {
                "q": query + " fork:false archived:false",
                "sort": "stars",
                "order": "desc",
                "per_page": 100,
                "page": page,
            }

            response = requests.get(
                url, headers=HEADERS, params=params, timeout=30
            )
            response.raise_for_status()

            for repo in response.json().get("items", []):
                repos[repo["full_name"]] = {
                    "name": repo["full_name"],
                    "url": repo["html_url"],
                    "description": repo.get("description") or "",
                    "stars": repo["stargazers_count"],
                    "language": repo.get("language") or "",
                    "updated_at": repo.get("updated_at"),
                }

            if len(response.json().get("items", [])) < 100:
                break

    return sorted(
        repos.values(),
        key=lambda x: x["stars"],
        reverse=True
    )

def main():
    today = datetime.now(timezone.utc).date()
    now = datetime.now(timezone.utc)

    history = []

    if HISTORY_FILE.exists():
        try:
            content = HISTORY_FILE.read_text(encoding="utf-8").strip()

            if content:
                history = json.loads(content)

            if not isinstance(history, list):
                print("Warning: history.json is not a list. Resetting history.")
                history = []

        except (json.JSONDecodeError, OSError) as e:
            print(f"Warning: Cannot read history.json: {e}")
            history = []

    repos = search_repositories()

    previous = {}
    if history:
        previous = {
            r["name"]: r["stars"]
            for r in history[-1]["repositories"]
        }

    for repo in repos:
        old_stars = previous.get(repo["name"], repo["stars"])
        repo["daily_growth"] = repo["stars"] - old_stars

    repos.sort(key=lambda x: x["stars"], reverse=True)

    snapshot = {
        "date": str(today),
        "collected_at": now.isoformat(),
        "repositories": repos
    }

    if history and history[-1]["date"] == str(today):
        history[-1] = snapshot
    else:
        history.append(snapshot)

    # 保留最近90天的数据
    history = history[-90:]
    HISTORY_FILE.write_text(
        json.dumps(history, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    top = repos[:50]
    growth = sorted(
        repos,
        key=lambda x: x["daily_growth"],
        reverse=True
    )[:20]

    lines = [
        "# AI Agent Skill Daily Ranking",
        "",
        f"> Last updated: {now.strftime('%Y-%m-%d %H:%M UTC')}",
        "",
        "## ⭐ Top 50 by Total Stars",
        "",
        "| Rank | Repository | Stars | Daily Growth | Language |",
        "|---:|---|---:|---:|---|",
    ]

    for i, r in enumerate(top, 1):
        lines.append(
            f"| {i} | [{r['name']}]({r['url']}) "
            f"| {r['stars']:,} | "
            f"{r['daily_growth']:+,} | {r['language']} |"
        )

    lines += [
        "",
        "## 🚀 Top 20 by Star Growth",
        "",
        "| Rank | Repository | Stars | Growth |",
        "|---:|---|---:|---:|",
    ]

    for i, r in enumerate(growth, 1):
        lines.append(
            f"| {i} | [{r['name']}]({r['url']}) "
            f"| {r['stars']:,} | {r['daily_growth']:+,} |"
        )

    lines += [
        "",
        "## Data",
        "",
        "- Source: GitHub Search API",
        "- Historical snapshots: `data/history.json`",
        "- Daily growth: compared with previous daily snapshot",
        "",
        "Note: Search results are keyword-based and may not cover every Skill.",
    ]

    README_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Updated {len(repos)} repositories.")

if __name__ == "__main__":
    main()
