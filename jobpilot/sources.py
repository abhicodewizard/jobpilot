"""Job discovery across public job boards + direct LinkedIn/Naukri search URLs."""
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import html
import re
import urllib.parse
import requests
from . import filters


def _parse_posted(val):
    """Return (epoch_seconds, human_label, date_str) from ISO string or Unix timestamp."""
    if val is None or val == "":
        return 0, "Recently", ""
    now = datetime.now(timezone.utc)
    dt = None
    try:
        if isinstance(val, (int, float)) or str(val).isdigit():
            dt = datetime.fromtimestamp(int(val), tz=timezone.utc)
        else:
            s = str(val).strip().replace("Z", "+00:00")
            dt = datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
    except Exception:
        return 0, str(val)[:10] or "Recently", str(val)[:10]
    diff_sec = max(0, (now - dt).total_seconds())
    hrs = int(diff_sec // 3600)
    days = int(diff_sec // 86400)
    if hrs < 1:
        lbl = "Just now"
    elif hrs < 24:
        lbl = f"{hrs}h ago (Today)"
    elif days == 1:
        lbl = "1 day ago"
    else:
        lbl = f"{days} days ago"
    return int(dt.timestamp()), lbl, dt.strftime("%Y-%m-%d %H:%M UTC")


def _clean(text):
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def fetch_remotive(role_query, limit=20):
    out = []
    try:
        r = requests.get("https://remotive.com/api/remote-jobs",
                         params={"search": role_query, "limit": limit}, timeout=20).json()
        for j in r.get("jobs", [])[:limit]:
            ts, ago, pdate = _parse_posted(j.get("publication_date"))
            out.append({
                "id": f"remotive-{j.get('id')}",
                "source": "Remotive",
                "title": j.get("title", ""),
                "company": j.get("company_name", ""),
                "location": j.get("candidate_required_location", "Remote"),
                "url": j.get("url", ""),
                "description": _clean(j.get("description", ""))[:1200],
                "posted": pdate,
                "posted_ago": ago,
                "posted_ts": ts,
            })
    except Exception:
        pass
    return out


def fetch_arbeitnow(limit=25):
    out = []
    try:
        r = requests.get("https://www.arbeitnow.com/api/job-board-api", timeout=20).json()
        for j in r.get("data", [])[:limit]:
            ts, ago, pdate = _parse_posted(j.get("created_at"))
            out.append({
                "id": f"arbeitnow-{j.get('slug')}",
                "source": "Arbeitnow",
                "title": j.get("title", ""),
                "company": j.get("company_name", ""),
                "location": j.get("location", "Remote") + (" (Remote)" if j.get("remote") else ""),
                "url": j.get("url", ""),
                "description": _clean(j.get("description", ""))[:1200],
                "posted": pdate,
                "posted_ago": ago,
                "posted_ts": ts,
            })
    except Exception:
        pass
    return out


def fetch_remoteok(limit=25):
    out = []
    try:
        r = requests.get("https://remoteok.com/api",
                         headers={"User-Agent": "JobPilotStudio/1.0"}, timeout=20).json()
        for j in r[1:limit + 1]:
            if not isinstance(j, dict):
                continue
            ts, ago, pdate = _parse_posted(j.get("date"))
            out.append({
                "id": f"remoteok-{j.get('id')}",
                "source": "RemoteOK",
                "title": j.get("position", ""),
                "company": j.get("company", ""),
                "location": j.get("location", "Remote") or "Remote",
                "url": j.get("url", ""),
                "description": _clean(j.get("description", ""))[:1200],
                "posted": pdate,
                "posted_ago": ago,
                "posted_ts": ts,
            })
    except Exception:
        pass
    return out


def portal_search_links(roles, location, exp_years):
    primary_role = (roles.split(",")[0] if roles else "Software Engineer").strip()
    q_role = urllib.parse.quote_plus(primary_role)
    q_loc = urllib.parse.quote_plus(location or "India")
    slug_role = re.sub(r"[^a-z0-9]+", "-", primary_role.lower()).strip("-")
    slug_loc = re.sub(r"[^a-z0-9]+", "-", (location or "india").lower()).strip("-")
    return {
        "LinkedIn": f"https://www.linkedin.com/jobs/search/?keywords={q_role}&location={q_loc}&f_TPR=r86400&f_E=1%2C2",
        "Naukri": f"https://www.naukri.com/{slug_role}-jobs-in-{slug_loc}?experience={int(exp_years or 0)}",
        "Indeed": f"https://in.indeed.com/jobs?q={q_role}&l={q_loc}&fromage=1",
        "Wellfound": f"https://wellfound.com/jobs?q={q_role}",
    }


def collect_jobs(cfg):
    roles = [r.strip() for r in (cfg.get("roles") or "").split(",") if r.strip()]
    with ThreadPoolExecutor(max_workers=6) as pool:  # parallel, so search is faster
        tasks = [pool.submit(fetch_remotive, role, 20) for role in roles[:5]]
        tasks += [pool.submit(fetch_remoteok, 100), pool.submit(fetch_arbeitnow, 100)]
        jobs = [j for t in tasks for j in t.result()]
    from . import jsearch
    jobs += jsearch.fetch_india(roles)
    if not jobs:
        raise RuntimeError("Job sites se connect nahi ho paya. Internet check karke dobara try karein")
    unique = {j["id"]: j for j in jobs if j["title"] and filters.check(j, cfg)[0]}
    return sorted(unique.values(), key=lambda x: -x.get("posted_ts", 0))
