"""HR email/phone actually published in a job post. Never guessed, never AI generated."""
import html
import re
from urllib.parse import urljoin
import requests

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
TEL = re.compile(r'href=["\']tel:([+\d\s()-]{10,18})', re.I)
PHONE = re.compile(r"(?:call|phone|mobile|contact|whatsapp)[^\d+]{0,25}((?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5})(?!\d)", re.I)
SKIP = ("noreply", "no-reply", "donotreply", "support@", "privacy", "abuse", "example.", "naukri.", "indeed.",
        "remotive.", "remoteok.", "arbeitnow.", "sentry", "wixpress", ".png", ".jpg", ".webp")


HR_BOX = re.compile(r"^(hr|careers?|recruit\w*|jobs?|talent\w*|hiring)[._-]?\w*@", re.I)


def _company_emails(website):
    """Only HR/careers mailboxes published on the company's own site."""
    if not website.startswith(("http://", "https://")):
        return []
    found = []
    for page in ("careers", "contact", "contact-us"):
        try:
            r = requests.get(urljoin(website, "/" + page), headers={"User-Agent": "Mozilla/5.0"}, timeout=8)
            if r.ok:
                found += [e for e in EMAIL.findall(html.unescape(r.text)) if HR_BOX.match(e)]
        except requests.RequestException:
            pass
    return found


def find_contacts(job):
    text, page_read = job.get("description", ""), False
    url = job.get("url", "")
    if url.startswith(("http://", "https://")):
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
            r.raise_for_status()
            text += " " + r.text
            page_read = True
        except requests.RequestException:
            pass
    tels = TEL.findall(text)
    text = html.unescape(text)
    emails = [e for e in EMAIL.findall(text) if not any(s in e.lower() for s in SKIP)]
    emails = emails or _company_emails(job.get("website", ""))
    plain = re.sub(r"<[^>]+>", " ", text)
    phones = [p.strip() for p in tels + PHONE.findall(plain)]
    return {"emails": list(dict.fromkeys(emails))[:3], "phones": list(dict.fromkeys(phones))[:3],
            "page_read": page_read}
