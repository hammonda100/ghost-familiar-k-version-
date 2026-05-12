import subprocess
import re
from pathlib import Path
from typing import Dict, List, Any, Optional
from collections import Counter
from datetime import datetime, timezone


def analyze_git_repos() -> Dict[str, Any]:
    home = Path.home()
    search_dirs = [
        home / "code",
        home / "projects",
        home / "dev",
        home / "src",
        home / "github",
        home / "gitlab",
        home / "repos",
    ]

    all_repos = []
    all_commits = []
    all_languages = Counter()
    all_readme_topics = []

    for search_dir in search_dirs:
        if not search_dir.exists():
            continue
        for git_dir in search_dir.rglob(".git"):
            if not git_dir.is_dir():
                continue
            repo_path = git_dir.parent
            repo_data = _analyze_repo(repo_path)
            if repo_data:
                all_repos.append(repo_data)
                all_commits.extend(repo_data.get("commits", []))
                for lang, count in repo_data.get("languages", {}).items():
                    all_languages[lang] += count
                all_readme_topics.extend(repo_data.get("readme_topics", []))

    if not all_repos:
        return {"error": "No git repositories found"}

    # Aggregate commit stats
    commit_messages = [c["message"] for c in all_commits]
    avg_message_length = sum(len(m) for m in commit_messages) / len(commit_messages) if commit_messages else 0

    # Commit frequency
    commit_dates = []
    for c in all_commits:
        try:
            dt = datetime.fromisoformat(c["date"].replace("Z", "+00:00"))
            commit_dates.append(dt)
        except Exception:
            continue

    commit_dates.sort()
    if len(commit_dates) > 1:
        total_span_days = (commit_dates[-1] - commit_dates[0]).days
        commit_frequency = len(commit_dates) / max(total_span_days, 1)
    else:
        commit_frequency = 0

    # Co-author detection
    coauthor_count = sum(1 for m in commit_messages if "co-authored-by" in m.lower())
    coauthor_ratio = coauthor_count / len(commit_messages) if commit_messages else 0

    return {
        "repo_count": len(all_repos),
        "total_commits": len(all_commits),
        "avg_commit_message_length": avg_message_length,
        "commit_frequency_per_day": commit_frequency,
        "languages": dict(all_languages.most_common(20)),
        "readme_topics": list(set(all_readme_topics))[:30],
        "coauthor_ratio": coauthor_ratio,
        "top_repos": [r["name"] for r in sorted(all_repos, key=lambda x: x["commit_count"], reverse=True)[:10]],
    }


def _analyze_repo(repo_path: Path) -> Optional[Dict[str, Any]]:
    try:
        # Get commits
        result = subprocess.run(
            ["git", "-C", str(repo_path), "log", "--format=%H|%ai|%s|%an"],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode != 0:
            return None

        commits = []
        authors = Counter()
        for line in result.stdout.strip().split("
"):
            if "|" not in line:
                continue
            parts = line.split("|", 3)
            if len(parts) == 4:
                commits.append({
                    "hash": parts[0],
                    "date": parts[1],
                    "message": parts[2],
                    "author": parts[3],
                })
                authors[parts[3]] += 1

        # Detect languages from file extensions
        lang_result = subprocess.run(
            ["git", "-C", str(repo_path), "ls-files"],
            capture_output=True, text=True, timeout=10
        )
        languages = Counter()
        if lang_result.returncode == 0:
            ext_map = {
                ".py": "Python", ".js": "JavaScript", ".ts": "TypeScript",
                ".rs": "Rust", ".go": "Go", ".rb": "Ruby", ".java": "Java",
                ".cpp": "C++", ".c": "C", ".h": "C/C++", ".cs": "C#",
                ".php": "PHP", ".swift": "Swift", ".kt": "Kotlin",
                ".html": "HTML", ".css": "CSS", ".scss": "SCSS",
                ".sql": "SQL", ".sh": "Shell", ".md": "Markdown",
                ".json": "JSON", ".yaml": "YAML", ".yml": "YAML",
                ".r": "R", ".scala": "Scala", ".clj": "Clojure",
                ".ex": "Elixir", ".erl": "Erlang", ".hs": "Haskell",
                ".lua": "Lua", ".nim": "Nim", ".zig": "Zig",
            }
            for file_path in lang_result.stdout.strip().split("
")[:1000]:
                ext = Path(file_path).suffix.lower()
                if ext in ext_map:
                    languages[ext_map[ext]] += 1

        # README topics
        readme_topics = []
        for readme_name in ["README.md", "README.rst", "README.txt", "README"]:
            readme_path = repo_path / readme_name
            if readme_path.exists():
                text = readme_path.read_text(encoding="utf-8", errors="ignore")
                # Extract topics from headings and bold text
                headings = re.findall(r'#{1,3}\s+(.+)', text)
                readme_topics.extend([h.strip() for h in headings[:10]])
                break

        return {
            "name": repo_path.name,
            "path": str(repo_path),
            "commit_count": len(commits),
            "commits": commits[:500],  # Limit
            "languages": dict(languages),
            "readme_topics": readme_topics,
            "authors": dict(authors.most_common(10)),
        }

    except Exception:
        return None
