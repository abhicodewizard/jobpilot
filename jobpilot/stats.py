"""Applications per week and response rate."""
from datetime import date, datetime, timedelta

RESPONDED = ("Interview", "Offer", "Rejected")


def summary(jobs, weeks=4, today=None):
    today = today or date.today()
    monday = today - timedelta(days=today.weekday())
    counts = [0] * weeks
    applied = responded = 0
    for j in jobs:
        status = j.get("status")
        if not (j.get("applied_at") or status in ("Applied",) + RESPONDED):
            continue
        applied += 1
        responded += status in RESPONDED
        try:
            day = datetime.strptime((j.get("applied_at") or j.get("updated_at", ""))[:10], "%Y-%m-%d").date()
        except ValueError:
            continue
        ago = (monday - (day - timedelta(days=day.weekday()))).days // 7
        if 0 <= ago < weeks:
            counts[weeks - 1 - ago] += 1
    return {"applied": applied, "responded": responded,
            "rate": round(100 * responded / applied) if applied else 0, "weeks": counts}
