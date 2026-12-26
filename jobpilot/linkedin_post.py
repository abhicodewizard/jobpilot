"""Daily LinkedIn Post generator (Text, Photo, or Video) tailored to candidate's resume."""
from datetime import datetime
import json
import os
import requests
from .resume import gemini_json
from . import linkedin_auth

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSTS_DIR = os.path.join(ROOT_DIR, "data", "linkedin_posts")
LATEST_POST_JSON = os.path.join(POSTS_DIR, "latest_post.json")


def _fetch_pixabay_photo(query, out_path):
    key = os.environ.get("PIXABAY_API_KEY", "")
    if not key:
        return None
    try:
        r = requests.get(
            "https://pixabay.com/api/",
            params={"key": key, "q": query, "image_type": "photo", "per_page": 5, "safesearch": "true"},
            headers={"User-Agent": "JobPilot/1.0"},
            timeout=20,
        ).json()
        for h in r.get("hits", []):
            url = h.get("largeImageURL") or h.get("webformatURL")
            if url:
                try:
                    resp = requests.get(url, headers={"User-Agent": "JobPilot/1.0"}, timeout=30)
                    resp.raise_for_status()
                    with open(out_path, "wb") as f:
                        f.write(resp.content)
                    return out_path
                except Exception:
                    continue
    except Exception:
        pass
    return None


def _fetch_pixabay_video(query, out_path):
    key = os.environ.get("PIXABAY_API_KEY", "")
    if not key:
        return None
    try:
        r = requests.get(
            "https://pixabay.com/api/videos/",
            params={"key": key, "q": query, "per_page": 5, "safesearch": "true"},
            headers={"User-Agent": "JobPilot/1.0"},
            timeout=20,
        ).json()
        for h in r.get("hits", []):
            for size in ("medium", "small", "large"):
                url = h.get("videos", {}).get(size, {}).get("url")
                if url:
                    try:
                        resp = requests.get(url, headers={"User-Agent": "JobPilot/1.0"}, timeout=60)
                        resp.raise_for_status()
                        with open(out_path, "wb") as f:
                            f.write(resp.content)
                        return out_path
                    except Exception:
                        continue
    except Exception:
        pass
    return None


def generate_post(cfg, resume_text, post_type="photo", topic=""):
    os.makedirs(POSTS_DIR, exist_ok=True)
    sys = (
        "You are an authentic career & tech LinkedIn ghostwriter. Return ONLY valid JSON. "
        "Write in a natural, human, first-person voice (no cringe buzzwords, no robotic emojis)."
    )
    usr = (
        f"Candidate Roles: {cfg.get('roles')}\n"
        f"Experience: {cfg.get('experience_years', 0)} years\n"
        f"Skills: {', '.join(cfg.get('skills', []))}\n"
        f"Resume:\n{resume_text[:3500]}\n\n"
        f"Post Type: {post_type}\n"
        f"Optional Topic/Angle: {topic or 'Share a practical project insight, learning, or career tip aligned with candidate skills'}\n\n"
        'Return JSON: {"hook":"1-line scroll-stopping opening","post_text":"full 120-180 word LinkedIn post with line breaks and 3-5 relevant hashtags",'
        '"media_query":"2-3 english keywords for a clean background photo/video"}'
    )
    data = gemini_json(cfg.get("model", "gemini-3.5-flash-lite"), sys, usr)
    media_file = None
    q = data.get("media_query") or "data analytics workspace"
    if post_type == "photo":
        media_file = _fetch_pixabay_photo(q, os.path.join(POSTS_DIR, "latest_post.jpg"))
    elif post_type == "video":
        media_file = _fetch_pixabay_video(q, os.path.join(POSTS_DIR, "latest_post.mp4"))

    result = {
        "post_type": post_type,
        "hook": data.get("hook", ""),
        "post_text": data.get("post_text", ""),
        "media_query": q,
        "media_file": media_file,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    with open(LATEST_POST_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return result


def load_latest_post():
    if not os.path.exists(LATEST_POST_JSON):
        return None
    try:
        with open(LATEST_POST_JSON, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _auth():
    tok = linkedin_auth.token()
    if not tok:
        raise RuntimeError("LinkedIn connect nahi hai. 'Connect with LinkedIn' dabayein")
    return {"Authorization": f"Bearer {tok}"}


def account():
    r = requests.get("https://api.linkedin.com/v2/userinfo", headers=_auth(), timeout=20)
    if r.status_code == 401:
        raise RuntimeError("LinkedIn connection expire ho gaya, dobara Connect karein")
    r.raise_for_status()
    return r.json()


def publish_via_api(post_text):
    """Publish the previewed text, with its photo, to the token owner's profile."""
    post = load_latest_post() or {}
    if post.get("posted_text") == post_text:
        raise RuntimeError("Ye post pehle hi publish ho chuki hai")
    photo = post.get("media_file") if post.get("post_type") == "photo" else None
    if post.get("post_type") == "video":
        raise RuntimeError("Video direct post supported nahi hai, LinkedIn par manually attach karein")
    if post.get("post_type") == "photo" and not (photo and os.path.exists(photo)):
        raise RuntimeError("Photo nahi bani (PIXABAY_API_KEY check karein). Dobara Generate karein")
    headers = {**_auth(), "X-Restli-Protocol-Version": "2.0.0"}
    author = f"urn:li:person:{account()['sub']}"
    share = {"shareCommentary": {"text": post_text}, "shareMediaCategory": "NONE"}
    if photo:
        r = requests.post(
            "https://api.linkedin.com/v2/assets?action=registerUpload", headers=headers, timeout=30,
            json={"registerUploadRequest": {
                "recipes": ["urn:li:digitalmediaRecipe:feedshare-image"], "owner": author,
                "serviceRelationships": [{"relationshipType": "OWNER",
                                          "identifier": "urn:li:userGeneratedContent"}]}})
        r.raise_for_status()
        value = r.json()["value"]
        url = value["uploadMechanism"]["com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest"]["uploadUrl"]
        with open(photo, "rb") as f:
            requests.put(url, data=f.read(), headers=_auth(), timeout=90).raise_for_status()
        share.update(shareMediaCategory="IMAGE", media=[{"status": "READY", "media": value["asset"]}])
    r = requests.post(
        "https://api.linkedin.com/v2/ugcPosts", headers=headers, timeout=30,
        json={"author": author, "lifecycleState": "PUBLISHED",
              "specificContent": {"com.linkedin.ugc.ShareContent": share},
              "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"}})
    r.raise_for_status()
    post["posted_text"] = post_text
    with open(LATEST_POST_JSON, "w", encoding="utf-8") as f:
        json.dump(post, f, ensure_ascii=False, indent=2)
    return "LinkedIn par post ho gaya!"
