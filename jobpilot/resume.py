"""Resume parser + Gemini AI profile analyzer."""
import json
import os
import time
import requests
from pypdf import PdfReader
from docx import Document


def extract_text(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        reader = PdfReader(path)
        return "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    if ext == ".doc":
        raise ValueError("Old .doc supported nahi hai, .docx ya PDF upload karein")
    if ext == ".docx":
        doc = Document(path)
        lines = [p.text for p in doc.paragraphs]
        lines += [c.text for t in doc.tables for row in t.rows for c in row.cells]
        return "\n".join(lines).strip()
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read().strip()


def _nvidia_json(system, user):
    nv_key = os.environ.get("NVIDIA_API_KEY", "")
    if not nv_key:
        raise RuntimeError("No NVIDIA_API_KEY")
    r = requests.post(
        "https://integrate.api.nvidia.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {nv_key}"},
        json={
            "model": "qwen/qwen4-35b-a3b",
            "messages": [{"role": "system", "content": system + " Return ONLY valid JSON."},
                         {"role": "user", "content": user}],
            "temperature": 0.5, "max_tokens": 2000,
        },
        timeout=45,
    )
    r.raise_for_status()
    t = r.json()["choices"][0]["message"]["content"]
    t = t.split("</think>")[-1].strip().replace("```json", "").replace("```", "").strip()
    return json.loads(t)


def gemini_json(model, system, user):
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key and os.environ.get("NVIDIA_API_KEY"):
        return _nvidia_json(system, user)
    if not key:
        raise RuntimeError("GEMINI_API_KEY environment variable missing.")
    models = list(dict.fromkeys([model, "gemini-3.5-flash-lite", "gemini-flash-latest"]))
    body = {
        "system_instruction": {"parts": [{"text": system}]},
        "contents": [{"parts": [{"text": user}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    last_err = None
    deadline = time.time() + 60  # never keep the app waiting for minutes
    for m in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
        for attempt in range(2):
            if time.time() > deadline:
                break
            try:
                r = requests.post(url, headers={"x-goog-api-key": key}, json=body, timeout=30)
                if r.status_code in (429, 500, 502, 503, 504):
                    last_err = f"Gemini busy ({r.status_code})"
                    time.sleep(2)
                    continue
                if r.status_code in (400, 401, 403):
                    raise RuntimeError(f"Gemini key ya request galat hai ({r.status_code})")
                if r.status_code == 404:
                    last_err = f"Model {m} nahi mila"
                    break
                r.raise_for_status()
                txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(txt.strip().replace("```json", "").replace("```", ""))
            except RuntimeError:
                raise
            except Exception as e:
                last_err = e
                time.sleep(2)
    if os.environ.get("NVIDIA_API_KEY"):
        return _nvidia_json(system, user)
    raise RuntimeError(f"AI API error: {last_err}")


def analyze_resume(text, model="gemini-3.5-flash-lite"):
    sys = "You are an expert technical recruiter. Return ONLY valid JSON."
    usr = (
        f"Resume text:\n{text[:12000]}\n\n"
        'Extract candidate profile in JSON: {"summary":"2-sentence summary",'
        '"skills":["skill1","skill2"],"suggested_roles":"comma separated roles",'
        '"experience_years":number}'
    )
    return gemini_json(model, sys, usr)
