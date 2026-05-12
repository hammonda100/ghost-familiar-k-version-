import sqlite3
import shutil
import tempfile
from pathlib import Path
from typing import Dict, List, Any, Optional
from collections import Counter
from datetime import datetime, timezone, timedelta


def analyze_browser_history() -> Dict[str, Any]:
    results = {
        "chrome": _analyze_chrome(),
        "firefox": _analyze_firefox(),
    }
    all_domains = Counter()
    all_search_queries = []
    session_lengths = []
    hour_distribution = Counter()

    for browser, data in results.items():
        if "error" in data:
            continue
        for domain, count in data.get("domains", {}).items():
            all_domains[domain] += count
        all_search_queries.extend(data.get("search_queries", []))
        session_lengths.extend(data.get("session_lengths", []))
        for h, c in data.get("hour_distribution", {}).items():
            hour_distribution[h] += c

    total_visits = sum(all_domains.values())
    top_domains = dict(all_domains.most_common(30))

    visual_domains = {"youtube.com", "instagram.com", "pinterest.com", "behance.net", "dribbble.com",
                      "imgur.com", "flickr.com", "unsplash.com", "pexels.com", "deviantart.com",
                      "artstation.com", "vimeo.com", "tiktok.com", "reddit.com"}
    video_domains = {"youtube.com", "vimeo.com", "tiktok.com", "netflix.com", "twitch.tv"}

    visual_visits = sum(c for d, c in all_domains.items() if any(vd in d for vd in visual_domains))
    video_visits = sum(c for d, c in all_domains.items() if any(vd in d for vd in video_domains))

    visual_ratio = visual_visits / total_visits if total_visits else 0
    video_ratio = video_visits / total_visits if total_visits else 0

    avg_session = sum(session_lengths) / len(session_lengths) if session_lengths else 0

    return {
        "total_visits": total_visits,
        "top_domains": top_domains,
        "visual_ratio": visual_ratio,
        "video_ratio": video_ratio,
        "avg_session_seconds": avg_session,
        "search_queries": all_search_queries[:50],
        "hour_distribution": dict(hour_distribution),
        "domain_count": len(all_domains),
    }


def _analyze_chrome() -> Dict[str, Any]:
    history_paths = [
        Path.home() / "Library/Application Support/Google/Chrome/Default/History",
        Path.home() / ".config/google-chrome/Default/History",
        Path.home() / "AppData/Local/Google/Chrome/User Data/Default/History",
    ]
    return _read_history_db(history_paths, "chrome")


def _analyze_firefox() -> Dict[str, Any]:
    firefox_dir = Path.home() / ".mozilla/firefox"
    if not firefox_dir.exists():
        firefox_dir = Path.home() / "Library/Application Support/Firefox/Profiles"
    if not firefox_dir.exists():
        return {"error": "Firefox not found"}

    profiles = list(firefox_dir.glob("*.default*"))
    if not profiles:
        return {"error": "No Firefox profiles found"}

    history_paths = [p / "places.sqlite" for p in profiles if (p / "places.sqlite").exists()]
    return _read_history_db(history_paths, "firefox")


def _read_history_db(paths: List[Path], browser: str) -> Dict[str, Any]:
    for path in paths:
        if not path.exists():
            continue
        try:
            with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
                tmp_path = tmp.name
            shutil.copy2(str(path), tmp_path)

            conn = sqlite3.connect(tmp_path)
            cursor = conn.cursor()

            if browser == "chrome":
                cursor.execute("SELECT url, title, visit_count, last_visit_time FROM urls ORDER BY visit_count DESC LIMIT 5000")
                rows = cursor.fetchall()
                domains = Counter()
                search_queries = []
                session_starts = []
                for url, title, count, last_visit in rows:
                    domain = _extract_domain(url)
                    if domain:
                        domains[domain] += count
                    if "google.com/search" in url or "duckduckgo.com" in url or "bing.com/search" in url:
                        q = _extract_search_query(url)
                        if q:
                            search_queries.append(q)
                    if last_visit:
                        try:
                            dt = datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=last_visit)
                            session_starts.append(dt.hour)
                        except Exception:
                            pass

                cursor.execute("SELECT visit_time FROM visits ORDER BY visit_time")
                visit_times = [r[0] for r in cursor.fetchall()]
                session_lengths = _compute_session_lengths(visit_times, is_chrome=True)

            else:
                cursor.execute("SELECT p.url, p.title, h.visit_date FROM moz_places p JOIN moz_historyvisits h ON p.id = h.place_id ORDER BY h.visit_date DESC LIMIT 5000")
                rows = cursor.fetchall()
                domains = Counter()
                search_queries = []
                session_starts = []
                for url, title, visit_date in rows:
                    domain = _extract_domain(url)
                    if domain:
                        domains[domain] += 1
                    if "google.com/search" in url or "duckduckgo.com" in url:
                        q = _extract_search_query(url)
                        if q:
                            search_queries.append(q)
                    if visit_date:
                        try:
                            dt = datetime.fromtimestamp(visit_date / 1_000_000, tz=timezone.utc)
                            session_starts.append(dt.hour)
                        except Exception:
                            pass

                cursor.execute("SELECT visit_date FROM moz_historyvisits ORDER BY visit_date")
                visit_times = [r[0] for r in cursor.fetchall()]
                session_lengths = _compute_session_lengths(visit_times, is_chrome=False)

            conn.close()
            Path(tmp_path).unlink(missing_ok=True)

            return {
                "domains": dict(domains.most_common(100)),
                "search_queries": search_queries[:50],
                "session_lengths": session_lengths,
                "hour_distribution": Counter(session_starts),
            }

        except Exception as e:
            continue

    return {"error": f"Could not read {browser} history"}


def _extract_domain(url: str) -> str:
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url)
        domain = parsed.netloc
        if domain.startswith("www."):
            domain = domain[4:]
        return domain
    except Exception:
        return ""


def _extract_search_query(url: str) -> str:
    try:
        from urllib.parse import parse_qs, urlparse
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        for key in ["q", "query", "search", "text"]:
            if key in qs:
                return qs[key][0]
        return ""
    except Exception:
        return ""


def _compute_session_lengths(visit_times: List[int], is_chrome: bool, gap_minutes: int = 30) -> List[int]:
    if not visit_times:
        return []
    if is_chrome:
        times = [(t / 1_000_000) - 11644473600 for t in visit_times]
    else:
        times = [t / 1_000_000 for t in visit_times]

    times.sort()
    sessions = []
    current_session = [times[0]]
    for t in times[1:]:
        if t - current_session[-1] > gap_minutes * 60:
            sessions.append(current_session)
            current_session = [t]
        else:
            current_session.append(t)
    sessions.append(current_session)

    return [int(s[-1] - s[0]) for s in sessions if len(s) > 1]
