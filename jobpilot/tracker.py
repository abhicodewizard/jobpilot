"""Job tracker: saves discovered, shortlisted, and applied jobs + statuses."""
import json
import os
import shutil
import threading
from datetime import datetime

from .paths import ROOT_DIR
JOBS_PATH = os.path.join(ROOT_DIR, "data", "jobs.json")


LOCK = threading.RLock()


def _load_jobs():
    if not os.path.exists(JOBS_PATH):
        return []
    try:
        with open(JOBS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        shutil.copy(JOBS_PATH, JOBS_PATH + ".corrupt")
        return []


def load_jobs():
    with LOCK:  # Windows: no reading while the file is being replaced
        return _load_jobs()


def save_jobs(jobs):
    os.makedirs(os.path.dirname(JOBS_PATH), exist_ok=True)
    tmp = JOBS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(jobs, f, ensure_ascii=False, indent=2)
    os.replace(tmp, JOBS_PATH)


def _merge_discovered(new_jobs, min_score=60):
    existing = load_jobs()
    by_id = {j["id"]: {**j, "is_new": False} for j in existing}
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    added = 0
    for j in new_jobs:
        jid = j["id"]
        if jid in by_id:
            by_id[jid]["match_score"] = j.get("match_score", by_id[jid].get("match_score", 0))
            by_id[jid]["match_reason"] = j.get("match_reason", by_id[jid].get("match_reason", ""))
            if j.get("posted_ago"):
                by_id[jid]["posted_ago"] = j["posted_ago"]
                by_id[jid]["posted"] = j.get("posted", "")
                by_id[jid]["posted_ts"] = j.get("posted_ts", 0)
            continue
        status = "Shortlisted" if j.get("match_score", 0) >= min_score else "Discovered"
        by_id[jid] = {
            **j,
            "status": status,
            "is_new": True,
            "updated_at": now,
            "kit": None,
            "notes": "",
        }
        added += 1
    merged = sorted(
        by_id.values(),
        key=lambda x: (0 if x.get("is_new") else 1, -x.get("match_score", 0), x.get("updated_at", "")),
    )
    save_jobs(merged)
    return added, merged


def _update_job(job_id, **fields):
    jobs = load_jobs()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    for j in jobs:
        if j["id"] == job_id:
            if fields.get("status") == "Applied" and not j.get("applied_at"):
                j["applied_at"] = now
            j.update(fields)
            j["updated_at"] = now
            save_jobs(jobs)
            return j
    return None


def merge_discovered(new_jobs, min_score=60):
    with LOCK:
        return _merge_discovered(new_jobs, min_score)


def update_job(job_id, **fields):
    with LOCK:
        return _update_job(job_id, **fields)
