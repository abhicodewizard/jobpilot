"""Connect with LinkedIn (OAuth). Keys and token stay in data/linkedin_auth.json on this laptop."""
import json
import os
import secrets
import time
import urllib.parse
import requests

PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "linkedin_auth.json")
REDIRECT = "http://localhost:8766/linkedin/callback"
_state = None


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(data):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(data, f)


def token():
    d = load()
    if d.get("token") and d.get("expires_at", 0) > time.time():
        return d["token"]
    return os.environ.get("LINKEDIN_ACCESS_TOKEN", "")


def start(client_id="", client_secret=""):
    """Return the LinkedIn login page URL."""
    global _state
    d = load()
    d["client_id"] = client_id.strip() or d.get("client_id", "")
    d["client_secret"] = client_secret.strip() or d.get("client_secret", "")
    if not d["client_id"] or not d["client_secret"]:
        raise RuntimeError("Pehli baar Client ID aur Client Secret dono bharein")
    _save(d)
    _state = secrets.token_urlsafe(24)
    return "https://www.linkedin.com/oauth/v2/authorization?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": d["client_id"], "redirect_uri": REDIRECT,
        "state": _state, "scope": "openid profile w_member_social"}, quote_via=urllib.parse.quote)


def finish(query):
    """Handle LinkedIn's redirect. Returns a message for the browser page."""
    global _state
    q = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
    if not _state or q.get("state") != _state:
        return "Link purana ho gaya. JobPilot mein dobara Connect dabayein."
    _state = None
    if not q.get("code"):
        return "LinkedIn connect cancel ho gaya."
    d = load()
    try:
        r = requests.post("https://www.linkedin.com/oauth/v2/accessToken", timeout=20, data={
            "grant_type": "authorization_code", "code": q["code"], "redirect_uri": REDIRECT,
            "client_id": d["client_id"], "client_secret": d["client_secret"]})
        r.raise_for_status()
        res = r.json()
        d.update(token=res["access_token"], expires_at=time.time() + int(res.get("expires_in", 0)))
    except (requests.RequestException, KeyError, ValueError):
        return "Connect nahi hua. Client ID, Secret aur Redirect URL check karein."
    _save(d)
    return "LinkedIn connect ho gaya. Ye tab band karke JobPilot par wapas jayein."


def disconnect():
    d = load()
    d.pop("token", None)
    d.pop("expires_at", None)
    _save(d)
    os.environ.pop("LINKEDIN_ACCESS_TOKEN", None)
