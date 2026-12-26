"""Gemini AI job matcher + tailored cover letter & screening answers."""
import json
import re
from .resume import gemini_json


def _keyword_score(cfg, job):
    text = f"{job['title']} {job.get('description', '')}".lower()
    hits = [s for s in cfg.get("skills", []) if re.search(rf"(?<!\w){re.escape(s.lower())}(?!\w)", text)]
    return min(90, 55 + 7 * len(hits)), "Skills: " + (", ".join(hits) or "title match only")


def score_jobs(cfg, resume_text, jobs):
    ranked = []
    for start in range(0, len(jobs), 20):
        batch = jobs[start:start + 20]
        compact = [{"i": i, "title": j["title"], "company": j["company"], "location": j["location"],
                    "desc": j.get("description", "")[:1200]} for i, j in enumerate(batch)]
        usr = (
            f"Target Roles: {cfg.get('roles')}\nExperience: {cfg.get('experience_years')} years\n"
            f"Candidate Resume:\n{resume_text[:6000]}\n\nJobs:\n{json.dumps(compact, ensure_ascii=False)}\n\n"
            "Score each job 0-100 on skills, role and required experience against the resume only. "
            "Do not assume requirements that are not written. "
            'Return [{"i": index, "score": 0-100, "reason": "short 1-line reason"}]'
        )
        try:
            res = gemini_json(cfg.get("model", "gemini-3.5-flash-lite"),
                              "You are a strict career matchmaker. Return ONLY a JSON array.", usr)
            by_idx = {int(s["i"]): s for s in res if isinstance(s, dict) and "i" in s}
        except Exception:
            by_idx = {}
        for i, j in enumerate(batch):
            score, reason = _keyword_score(cfg, j)
            if i in by_idx:
                score, reason = int(by_idx[i].get("score", score)), by_idx[i].get("reason", reason)
            ranked.append({**j, "match_score": score, "match_reason": reason})
    return sorted(ranked, key=lambda x: -x["match_score"])


def generate_application_kit(cfg, resume_text, job):
    sys = "You are an expert job application assistant. Return ONLY valid JSON."
    usr = (
        f"Candidate Resume:\n{resume_text[:5000]}\n\n"
        f"Target Job:\nTitle: {job.get('title')}\nCompany: {job.get('company')}\n"
        f"Description: {job.get('description', '')[:1200]}\n\n"
        'Return JSON: {"cover_letter":"concise 120-word tailored cover letter",'
        '"why_this_role":"2-sentence answer for Why do you want to join us?",'
        '"matching_skills":["skill1","skill2"],'
        '"missing_skills":["skill3","skill4"],'
        '"interview_qa":[{"q":"likely interview question","a":"concise 2-sentence answer"}],'
        '"key_highlights":["bullet 1","bullet 2","bullet 3"]}'
    )
    return gemini_json(cfg.get("model", "gemini-3.5-flash-lite"), sys, usr)
