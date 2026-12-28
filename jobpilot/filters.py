"""Hard rules (no AI): role, experience and location must fit before a job is shown."""
import re

CITIES = ("india", "meerut", "delhi", "ncr", "noida", "gurgaon", "gurugram", "ghaziabad", "faridabad",
          "bengaluru", "bangalore", "mumbai", "pune", "hyderabad", "chennai", "kolkata", "ahmedabad",
          "jaipur", "lucknow", "chandigarh", "indore")
GENERIC_REMOTE = {"", "remote", "worldwide", "anywhere", "global", "asia", "apac"}
SENIOR = re.compile(r"\b(senior|sr\.?|lead|principal|staff|manager|head|director|architect|expert|vp|l[2-9]|ii|iii|iv)\b", re.I)
ALIASES = {
    "data analyst": r"data\s+analy(st|tics)|reporting analyst|\b(bi|power\s*bi|sql) analyst",
    "mis executive": r"\bmis\b",
    "junior data analyst": r"data\s+analy(st|tics)",
    "business analyst": r"business\s+(data\s+)?analyst",
    "it support specialist": r"\bit\s+support|desktop\s+support|desktop\s+engineer|technical\s+support\s+(engineer|executive)",
}


def role_ok(title, roles):
    for role in (r.strip().lower() for r in (roles or "").split(",")):
        if role and re.search(ALIASES.get(role, re.escape(role)), title or "", re.I):
            return True
    return False


def min_experience(job):
    """Lowest years of experience the job asks for, or None if it does not say."""
    slug = re.search(r"-(\d+)-to-\d+-years?", job.get("url", ""))
    if slug:
        return int(slug.group(1))
    text = f"{job.get('title', '')} {job.get('description', '')}".lower()
    m = (re.search(r"\b(\d{1,2})\s*(?:-|–|to)\s*\d{1,2}\s*\+?\s*(?:years?|yrs?)", text)
         or re.search(r"\b(\d{1,2})\s*\+\s*(?:years?|yrs?)", text)
         or re.search(r"(?:minimum|min\.?|at least)\s*(?:of\s*)?(\d{1,2})\s*(?:years?|yrs?)", text)
         or re.search(r"\b(\d{1,2})\s*(?:years?|yrs?)(?:\s+of)?\s+(?:\w+\s+){0,2}experience", text))
    return int(m.group(1)) if m and int(m.group(1)) <= 15 else None


def location_ok(job, remote_only=False):
    loc = (job.get("location") or "").lower()
    is_remote = "remote" in loc or job.get("source") in ("Remotive", "RemoteOK")
    if remote_only and not is_remote:
        return False
    if any(re.search(rf"\b{c}\b", loc) for c in CITIES):
        return True
    bare = re.sub(r"\(?remote\)?", "", loc).strip(" ,-")
    return job.get("source") != "Arbeitnow" and bare in GENERIC_REMOTE


def check(job, cfg):
    """Return (ok, note)."""
    title = job.get("title", "")
    exp = float(cfg.get("experience_years") or 0)
    if not role_ok(title, cfg.get("roles", "")):
        return False, "Role match nahi"
    if exp < 3 and SENIOR.search(title):
        return False, "Senior level role"
    need = min_experience(job)
    if need is not None and need > exp + float(cfg.get("max_exp_slack", 0)):
        return False, f"{need}+ saal experience chahiye"
    if need is None and cfg.get("strict", True):
        if not re.search(r"\b(fresher|junior|jr|intern|trainee|entry)\b", title, re.I):
            return False, "Experience pata nahi"
    desc = job.get("description", "").lower()
    if len(desc) > 200 and cfg.get("skills"):
        hits = [s for s in cfg.get("skills", []) if re.search(rf"(?<!\w){re.escape(s.lower())}(?!\w)", desc)]
        if len(hits) < 2:
            return False, "Resume ki skills match nahi"
    if not location_ok(job, bool(cfg.get("remote_only"))):
        return False, "Location eligible nahi"
    return True, "Experience verify karein" if need is None else f"Min experience: {need} yr"
