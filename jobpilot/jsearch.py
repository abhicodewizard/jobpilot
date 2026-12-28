"""India jobs with full descriptions, via OpenWeb Ninja JSearch (Google for Jobs)."""
import json
import os
import time
import requests
from .paths import ROOT_DIR
from .sources import _parse_posted, _clean

CACHE = os.path.join(ROOT_DIR, "data", "jsearch_cache.json")
CACHE_HOURS = 12  # the free plan has a small monthly quota


def _convert(j):
    ts, ago, pdate = _parse_posted(j.get("job_posted_at_datetime_utc"))
    place = ", ".join(p for p in (j.get("job_city"), j.get("job_state"), "India") if p)
    return {"id": f"jsearch-{j.get('job_id')}", "source": j.get("job_publisher") or "Google Jobs",
            "title": j.get("job_title") or "", "company": j.get("employer_name") or "",
            "location": place + (" (Remote)" if j.get("job_is_remote") else ""),
            "url": j.get("job_apply_link") or "", "description": _clean(j.get("job_description"))[:8000],
            "website": j.get("employer_website") or "", "posted": pdate, "posted_ago": ago, "posted_ts": ts}


def fetch_india(roles):
    key = os.environ.get("JSEARCH_API_KEY", "")
    if not key or not roles:
        return []
    try:
        with open(CACHE, encoding="utf-8") as f:
            cached = json.load(f)
        if cached["roles"] == roles and time.time() - cached["at"] < CACHE_HOURS * 3600:
            return cached["jobs"]
    except (OSError, ValueError, KeyError):
        pass
    jobs, ok = [], False
    for role in roles[:3]:
        try:
            r = requests.get("https://api.openwebninja.com/jsearch/search-v2", headers={"x-api-key": key},
                             params={"query": f"{role} fresher jobs in India", "country": "in",
                                     "date_posted": "week"}, timeout=30)
            r.raise_for_status()
            jobs += [_convert(j) for j in r.json()["data"]["jobs"]]
            ok = True
        except (requests.RequestException, KeyError, TypeError, ValueError):
            continue
    if ok:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump({"roles": roles, "at": time.time(), "jobs": jobs}, f)
    return jobs
