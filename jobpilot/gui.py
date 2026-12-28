"""JobPilot Classic Desk (Brave Edition): 3-column Jobs | Direct Apply & Prep | HR Direct Links."""
import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import threading
import urllib.parse
import yaml

from . import browser_link, contacts, filters, linkedin_auth, linkedin_post, matcher, resume, sources, stats, tracker, ux

from .paths import ROOT_DIR
CONFIG_PATH = os.path.join(ROOT_DIR, "config.yaml")
RESUMES_DIR = os.path.join(ROOT_DIR, "data", "resumes")
PORT = 8766
APP_TOKEN = secrets.token_urlsafe(32)


def _sync_registry_env():
    if os.name == "nt":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as k:
                for name in ("GEMINI_API_KEY", "PIXABAY_API_KEY", "NVIDIA_API_KEY",
                             "LINKEDIN_ACCESS_TOKEN", "JSEARCH_API_KEY"):
                    if not os.environ.get(name):
                        try:
                            val, _ = winreg.QueryValueEx(k, name)
                            if val:
                                os.environ[name] = val
                        except OSError:
                            pass
        except OSError:
            pass


_sync_registry_env()

STATE = {
    "searching": False,
    "status": "Ready",
    "last_found": 0,
    "error": "",
}
LOCK = threading.Lock()


def load_cfg():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {"roles": "Data Analyst, MIS Executive, Junior Data Analyst", "experience_years": 0,
            "location": "India", "min_match_score": 60}


def save_cfg(updates):
    cfg = load_cfg()
    cfg.update(updates)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)
    return cfg


def get_resume_text(cfg):
    rf = cfg.get("resume_file", "")
    if rf and os.path.exists(rf):
        return resume.extract_text(rf)
    return cfg.get("resume_summary", "") or f"Roles: {cfg.get('roles', '')}. Skills: {', '.join(cfg.get('skills', []))}"


def visible_jobs():
    """Filter on every read, so old or externally synced jobs also follow the rules."""
    cfg = load_cfg()
    min_score = int(cfg.get("min_match_score", 60))
    out = []
    for j in tracker.load_jobs():
        ok, note = filters.check(j, cfg)
        if j.get("status") in ("Applied", "Interview", "Offer", "Rejected"):
            out.append(j)
        elif ok and j.get("match_score", 0) >= min_score:
            if "Synced from your linked" in j.get("description", ""):
                note += " · Job description nahi mili, score andaza hai"
            out.append({**j, "match_reason": f"{j.get('match_reason', '')} | {note}"})
    return out


def run_job_search():
    with LOCK:
        if STATE["searching"]:
            return False
        STATE["searching"] = True
        STATE["status"] = "Searching jobs..."
        STATE["error"] = ""

    def worker():
        try:
            cfg = load_cfg()
            raw_jobs = sources.collect_jobs(cfg)
            with LOCK:
                STATE["status"] = f"Matching {len(raw_jobs)} jobs..."
            r_text = get_resume_text(cfg)
            scored = matcher.score_jobs(cfg, r_text, raw_jobs) if raw_jobs else []
            added, _ = tracker.merge_discovered(scored, int(cfg.get("min_match_score", 60)))
            with LOCK:
                STATE["last_found"] = added
                STATE["status"] = f"{len(scored)} matched ({added} new)"
        except Exception as e:
            with LOCK:
                STATE["error"] = str(e)
                STATE["status"] = "Error"
        finally:
            with LOCK:
                STATE["searching"] = False

    threading.Thread(target=worker, daemon=True).start()
    return True


HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>JobPilot — Career Desk</title>
<style>
:root{--bg:#f3f4f6;--surface:#fff;--subtle:#f7f8fa;--border:#dde1e6;--ink:#1c232b;--muted:#46515d;--dim:#66717e;--accent:#1f4e8c}
*{box-sizing:border-box;margin:0;padding:0}
body{font:14px/1.5 'Segoe UI',system-ui,sans-serif;background:var(--bg);color:var(--ink);display:flex;flex-direction:column;height:100vh;overflow:hidden}
button,input,select,textarea{font:inherit;color:inherit}
:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.header,.toolbar{background:var(--surface);border-bottom:1px solid var(--border);display:flex;gap:12px;flex-wrap:wrap;padding:10px 20px}
.header{align-items:center;justify-content:space-between}
.brand h1{font-size:18px;font-weight:600}
.hdr-right{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.toolbar{align-items:flex-end}
.chip{font-size:13px;color:var(--dim);border:0;background:none}
select.chip{border:1px solid var(--border);border-radius:6px;padding:6px 8px;color:var(--ink)}
.chip.ok{color:var(--accent)}
.btn{padding:7px 14px;border-radius:6px;border:1px solid var(--border);background:var(--surface);cursor:pointer}
.btn:hover{background:var(--subtle)}
.btn-dark,.btn-dark:hover{background:var(--accent);border-color:var(--accent);color:#fff}
.btn-dark:hover{filter:brightness(1.12)}
.btn:disabled{opacity:.45;cursor:not-allowed}
.resume-box{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--muted);padding-bottom:1px}
.field{display:flex;flex-direction:column;gap:3px}
.field label{white-space:nowrap;font-size:12px;color:var(--dim)}
.field input,.field select,.footer-bar input{padding:7px 10px;border:1px solid var(--border);border-radius:6px;background:var(--surface)}
.workspace{flex:1;min-height:0;display:grid;grid-template-columns:1.05fr 1.25fr .8fr;gap:1px;background:var(--border)}
.panel{background:var(--surface);display:flex;flex-direction:column;min-height:0;min-width:0}
.panel-hdr{padding:10px 16px;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
.panel-hdr h2{font-size:15px;font-weight:600}
.seg{display:flex;gap:2px}
.seg button{border:0;background:none;padding:5px 10px;border-radius:6px;color:var(--muted);cursor:pointer;font-size:13px}
.seg button.active{background:#e8eef7;color:var(--accent);font-weight:600}
.scroll-col{flex:1;overflow-y:auto;padding:12px 16px;display:flex;flex-direction:column;gap:10px}
#jobList{padding:0;gap:0}
.job-row{padding:14px 16px;border-bottom:1px solid var(--border);border-left:3px solid transparent;cursor:pointer;flex-shrink:0}
.job-row:hover{background:var(--subtle)}
.job-row.selected{background:#eef3fa;border-left-color:var(--accent)}
.jr-top{display:flex;justify-content:space-between;align-items:flex-start;gap:10px}
.jr-title{font-size:14.5px;font-weight:600}
.jr-score{font-size:12px;color:var(--dim);white-space:nowrap}
.jr-score.high{color:#1d6b3a;font-weight:600}
.jr-meta{font-size:13px;color:var(--muted);margin-top:2px}
.jr-reason{font-size:12.5px;color:var(--dim);margin-top:4px}
.card-block{padding:2px 0 14px;border-bottom:1px solid var(--border);overflow-wrap:anywhere;flex-shrink:0}
.pre{white-space:pre-wrap}
.card-block-title{font-size:13px;font-weight:600;margin-bottom:4px}
.hr-link{display:flex;justify-content:space-between;gap:8px;width:100%;padding:9px 12px;border:1px solid var(--border);border-radius:6px;background:var(--surface);cursor:pointer;text-align:left;overflow-wrap:anywhere}
.hr-link span{color:var(--accent);font-size:12.5px}
.footer-bar{padding:10px 16px;border-top:1px solid var(--border);display:flex;gap:8px}
.toast{position:fixed;bottom:18px;right:20px;background:var(--ink);color:#fff;padding:9px 14px;border-radius:6px;display:none;z-index:9}
@media(max-width:900px){body{height:auto;overflow:auto}.workspace{display:flex;flex-direction:column}.scroll-col{max-height:60vh}}
</style>
</head>
<body>
  <header class="header">
    <div class="brand">
      
      <div>
        <h1>JobPilot</h1>
        
      </div>
    </div>
    <div class="hdr-right">
      <div class="seg" style="margin-right:4px;">
        <button class="active" id="viewJobsBtn" onclick="switchView('jobs', this)">Jobs</button>
        <button id="viewPostBtn" onclick="switchView('post', this)">LinkedIn post</button>
      </div>
      <span class="chip ok" id="braveBadge" style="display:none;">Brave: Linked</span>
      <select id="topMode" class="chip" onchange="changeMode(this.value)">
        <option value="copilot">Manual search</option>
        <option value="discovery">Search only</option>
        <option value="tracker">Auto search (30 min)</option>
      </select>
      <span class="chip" id="statusPill" style="cursor:default;">Ready</span>
      <button class="btn btn-outline" onclick="exportCsv()">Export CSV</button>
      <button class="btn btn-dark" id="searchBtn" onclick="startSearch()">Find jobs</button>
    </div>
  </header>

  <section class="toolbar" id="jobsToolbar">
    <div class="resume-box">
      <input id="resumeFile" type="file" accept=".pdf,.docx,.txt" style="display:none;" onchange="uploadResume()" />
      <button class="btn btn-dark" style="padding:5px 11px;" onclick="document.getElementById('resumeFile').click()">Upload resume</button>
      <span id="resumeName">No resume uploaded</span>
    </div>

    <div class="field" style="flex:1.4;min-width:170px;">
      <label>Job roles</label>
      <input id="cfg_roles" type="text" placeholder="Software Engineer, Analyst" />
    </div>
    <div class="field" style="width:130px;">
      <label>Experience (years)</label>
      <input id="cfg_exp" type="number" min="0" max="40" />
    </div>
    <div class="field" style="flex:1;min-width:120px;">
      <label>Location</label>
      <input id="cfg_loc" type="text" placeholder="India, Remote" />
    </div>
    <div class="field" style="width:86px;">
      <label>Minimum match %</label>
      <input id="cfg_min_score" type="number" min="10" max="95" />
    </div>
    <button class="btn btn-outline" onclick="saveAndSearch()">Save and search</button>
    <button class="btn btn-outline" onclick="openPortal('LinkedIn')">LinkedIn</button>
    <button class="btn btn-outline" onclick="openPortal('Naukri')">Naukri</button>
    <button class="btn btn-outline" onclick="openPortal('Indeed')">Indeed</button>
  </section>

  <!-- 3-Column Desk -->
  <main class="workspace" id="jobsView">
    <!-- Column 1: All Jobs -->
    <section class="panel">
      <div class="panel-hdr">
        <h2 id="feedCount">Jobs (0)</h2>
        <div style="display:flex;align-items:center;gap:6px;">
          <div class="seg">
            <button class="active" onclick="setFilter('ALL', this)">All</button>
            <button onclick="setFilter('Shortlisted', this)">Shortlisted</button>
            <button onclick="setFilter('Applied', this)">Applied</button>
          </div>
          <button class="btn btn-outline" id="refreshBtn" onclick="startSearch()" style="padding:4px 10px;font-size:11.5px;" title="Fetch latest jobs and bring new ones to the top">↻ Refresh</button>
        </div>
      </div>
      <div class="scroll-col" id="jobList"></div>
    </section>

    <!-- Column 2: Direct Apply & Cover Letter -->
    <section class="panel">
      <div class="panel-hdr">
        <h2 id="detailTitle">Job details</h2>
        <div style="display:flex;gap:6px;">
          <button class="btn btn-outline" id="kitBtn" onclick="generateKit()" disabled>Write cover letter</button>
          <button class="btn btn-dark" id="applyBtn" onclick="oneTapApply()" disabled>Apply on site</button>
        </div>
      </div>
      <div class="scroll-col" id="detailPane">
        <div class="card-block">Upload your resume above to automatically match jobs, unlock direct apply links in Brave, and see published HR contacts on the right.</div>
      </div>
      <div class="footer-bar">
        <input id="detailNotes" type="text" placeholder="Add personal notes (e.g. HR call Friday 3 PM)..." style="flex:1;padding:6px 10px;border:1px solid var(--border);border-radius:6px;font-size:12.5px;background:var(--surface);outline:none;" onchange="updateSelectedNotes(this.value)" disabled />
        <select id="detailStatus" class="btn btn-outline" onchange="updateSelectedStatus(this.value)" disabled>
          <option value="Discovered">Discovered</option>
          <option value="Shortlisted">Shortlisted</option>
          <option value="Applied">Applied</option>
          <option value="Interview">Interview</option>
          <option value="Offer">Offer</option>
          <option value="Rejected">Rejected</option>
        </select>
      </div>
    </section>

    <!-- Column 3: Direct HR Links -->
    <section class="panel">
      <div class="panel-hdr">
        <h2>HR contact</h2>
      </div>
      <div class="scroll-col" id="hrPane">
        <div class="card-block">Job select karein. Job post mein HR email ya phone hoga to yahan dikhega.</div>
      </div>
    </section>
  </main>

  <!-- Daily LinkedIn Post Studio View -->
  <main class="workspace" id="postView" style="display:none;grid-template-columns:0.9fr 1.2fr 0.9fr;">
    <section class="panel">
      <div class="panel-hdr"><h2>Post settings</h2></div>
      <div class="scroll-col">
        <div class="field">
          <label>Post Format</label>
          <select id="postType" style="padding:7px 10px;border:1px solid var(--border);border-radius:6px;font-size:13px;background:var(--surface);">
            <option value="photo">Photo + Text Post</option>
            <option value="video">Video + Text Post</option>
            <option value="text">Text Only Post</option>
          </select>
        </div>
        <div class="field">
          <label>Optional Topic (leave blank for auto-pick from resume)</label>
          <input id="postTopic" type="text" placeholder="e.g. SQL optimization tip, Power BI project..." />
        </div>
        <button class="btn btn-dark" id="genPostBtn" onclick="generateDailyPost()">Generate Today's Post</button>
        <div class="card-block" style="margin-top:8px;">
          <div class="card-block-title">Daily Morning Auto-Generator</div>
          <label style="display:flex;align-items:center;gap:8px;font-size:12.5px;cursor:pointer;">
            <input type="checkbox" id="dailyAutoChk" />
            Prepare a fresh post every morning
          </label>
          <div class="field" style="margin-top:8px;">
            <label>Morning Time (24h)</label>
            <input id="dailyTime" type="time" value="09:00" />
          </div>
          <button class="btn btn-outline" style="margin-top:8px;width:100%;" onclick="savePostSchedule()">Save Morning Schedule</button>
        </div>
      </div>
    </section>

    <section class="panel">
      <div class="panel-hdr">
        <h2>Preview</h2>
        <div style="display:flex;gap:6px;">
          <button class="btn btn-outline" onclick="copyPostText()">Copy Text</button>
          <button class="btn btn-dark" onclick="postNow()">Post on LinkedIn</button>
        </div>
      </div>
      <div class="scroll-col">
        <textarea id="postPreviewText" rows="16" style="width:100%;height:100%;padding:12px;border:1px solid var(--border);border-radius:7px;font-family:inherit;font-size:13px;line-height:1.55;resize:none;outline:none;" placeholder="Click 'Generate Today's Post' to create a personalized LinkedIn post based on your resume..."></textarea>
      </div>
    </section>

    <section class="panel">
      <div class="panel-hdr">
        <h2>Photo or video</h2>
        <button class="btn btn-outline" style="padding:4px 10px;font-size:11.5px;" onclick="api('/api/open-post-folder','POST')">Open Folder</button>
      </div>
      <div class="scroll-col" id="postMediaBox">
        <div class="card-block">No media generated yet. Choose Photo or Video format and click Generate.</div>
      </div>
    </section>
  </main>

  <div class="toast" id="toast">Done</div>

<script>
let ALL_JOBS = [];
let PORTALS = {};
let SELECTED_ID = null;
let CUR_FILTER = 'ALL';

function esc(s) {
  return String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

async function api(url, method = 'GET', body = null) {
  const opts = { method, headers: { 'X-App-Token': '__APP_TOKEN__' } };
  if (body) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
  const r = await fetch(url, opts);
  return r.json();
}

function toast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg; t.style.display = 'block';
  clearTimeout(t.timer);
  t.timer = setTimeout(() => t.style.display = 'none', 2600);
}

async function loadConfig() {
  const c = await api('/api/config');
  document.getElementById('cfg_roles').value = c.roles || '';
  document.getElementById('cfg_exp').value = c.experience_years ?? 0;
  document.getElementById('cfg_loc').value = c.location || '';
  document.getElementById('cfg_min_score').value = c.min_match_score ?? 60;
  document.getElementById('topMode').value = c.mode || 'copilot';
  const rf = c.resume_file ? c.resume_file.split(/[\\/]/).pop() : '';
  document.getElementById('resumeName').textContent = rf ? rf : 'No resume uploaded';
  PORTALS = c.portals || {};
  document.getElementById('braveBadge').textContent = c.brave_ok ? 'Brave: Linked' : 'Default Browser';
  if (c.daily_post_type) document.getElementById('postType').value = c.daily_post_type;
  document.getElementById('dailyAutoChk').checked = !!c.daily_post_enabled;
  if (c.daily_post_time) document.getElementById('dailyTime').value = c.daily_post_time;
}

function switchView(v, btn) {
  document.getElementById('viewJobsBtn').classList.remove('active');
  document.getElementById('viewPostBtn').classList.remove('active');
  btn.classList.add('active');
  document.getElementById('jobsToolbar').style.display = v === 'jobs' ? 'flex' : 'none';
  document.getElementById('jobsView').style.display = v === 'jobs' ? 'grid' : 'none';
  document.getElementById('postView').style.display = v === 'post' ? 'grid' : 'none';
  if (v === 'post') loadLatestPost();
}

async function loadLatestPost() {
  const p = await api('/api/latest-post');
  if (p && p.post_text) renderPost(p);
}

function renderPost(p) {
  document.getElementById('postPreviewText').value = p.post_text || '';
  const box = document.getElementById('postMediaBox');
  if (p.post_type === 'photo' && p.media_file) {
    box.innerHTML = `
      <img src="/api/post-media?token=__APP_TOKEN__&t=${Date.now()}" style="width:100%;max-height:360px;object-fit:contain;border-radius:7px;border:1px solid var(--border);background:#09090b;" />
      <div style="display:flex;gap:8px;margin-top:4px;">
        <button class="btn btn-outline" style="flex:1;" onclick="copyMedia()">Copy Photo</button>
        <button class="btn btn-dark" style="flex:1;" onclick="postNow()">Post on LinkedIn</button>
      </div>
      <div class="card-block" style="font-size:12px;color:var(--muted);">Preview check karein, phir <b>Post on LinkedIn</b> dabayein. Text aur photo dono post honge.</div>`;
  } else if (p.post_type === 'video' && p.media_file) {
    box.innerHTML = `
      <video controls src="/api/post-media?token=__APP_TOKEN__&t=${Date.now()}" style="width:100%;max-height:360px;border-radius:7px;border:1px solid var(--border);background:#09090b;"></video>
      <div style="display:flex;gap:8px;margin-top:4px;">
        <button class="btn btn-outline" style="flex:1;" onclick="api('/api/open-post-folder','POST')">Open Video Folder</button>
        <button class="btn btn-dark" style="flex:1;" onclick="postNow()">Post on LinkedIn</button>
      </div>
      <div class="card-block" style="font-size:12px;color:var(--muted);">Video direct post nahi hota, ise LinkedIn par manually attach karein.</div>`;
  } else {
    box.innerHTML = `
      <div class="card-block">Text-only post ready (no media attached).</div>
      <button class="btn btn-dark" style="width:100%;" onclick="postNow()">Post on LinkedIn</button>`;
  }
}

async function generateDailyPost() {
  const btn = document.getElementById('genPostBtn');
  btn.disabled = true; btn.textContent = 'Generating...';
  try {
    const res = await api('/api/generate-post', 'POST', {
      post_type: document.getElementById('postType').value,
      topic: document.getElementById('postTopic').value.trim()
    });
    if (res.ok && res.post) {
      renderPost(res.post);
      toast('LinkedIn post ready!');
    } else {
      toast('Error: ' + (res.error || 'Failed'));
    }
  } finally {
    btn.disabled = false; btn.textContent = "Generate Today's Post";
  }
}

async function savePostSchedule() {
  const res = await api('/api/save-post-schedule', 'POST', {
    daily_post_enabled: document.getElementById('dailyAutoChk').checked,
    daily_post_time: document.getElementById('dailyTime').value || '09:00',
    daily_post_type: document.getElementById('postType').value,
  });
  toast(res.msg || 'Morning schedule saved');
}

async function copyPostText() {
  await copyText(document.getElementById('postPreviewText').value);
}

async function copyMedia() {
  const r = await api('/api/copy-media', 'POST');
  toast(r.ok ? 'Photo copied! Press Ctrl+V in LinkedIn' : 'Could not copy photo');
}

async function postNow() {
  const text = document.getElementById('postPreviewText').value.trim();
  if (!text) { toast('Pehle post generate karein'); return; }
  const who = await api('/api/linkedin-account');
  if (!who.ok) { alert(who.error); return; }
  if (!confirm(`${who.name} ke LinkedIn par ye post PUBLIC publish karein?`)) return;
  toast('Posting...');
  const res = await api('/api/publish-post', 'POST', { text });
  alert(res.ok ? res.msg : 'Post nahi hui: ' + res.error);
}

async function saveAndSearch() {
  await api('/api/config', 'POST', {
    roles: document.getElementById('cfg_roles').value.trim(),
    experience_years: Number(document.getElementById('cfg_exp').value),
    location: document.getElementById('cfg_loc').value.trim(),
    min_match_score: Number(document.getElementById('cfg_min_score').value),
  });
  await loadConfig();
  await startSearch();
}

async function changeMode(mode) {
  await api('/api/config', 'POST', { mode });
  toast('Mode updated');
}

async function uploadResume() {
  const inp = document.getElementById('resumeFile');
  if (!inp.files.length) return;
  const fd = new FormData();
  fd.append('file', inp.files[0]);
  document.getElementById('resumeName').textContent = 'Analyzing resume...';
  const r = await fetch('/api/upload-resume', { method: 'POST', headers: { 'X-App-Token': '__APP_TOKEN__' }, body: fd });
  const data = await r.json();
  if (data.ok) {
    await loadConfig();
    toast('Resume saved. Finding jobs...');
    await startSearch();
  } else {
    toast('Error: ' + (data.error || 'Failed'));
  }
}

function openPortal(name) {
  if (PORTALS[name]) openInBrave(PORTALS[name]);
}

function openInBrave(url) {
  api('/api/open-brave', 'POST', { url }).then(r => { if (!r.ok) toast('Brave/Chrome/Edge nahi mila, link copy karke kholein'); });
}

async function startSearch() {
  await api('/api/search', 'POST');
  wasSearching = true;
  pollStatus();
}

function setFilter(f, btn) {
  CUR_FILTER = f;
  btn.parentElement.querySelectorAll('button').forEach(t => t.classList.remove('active'));
  btn.classList.add('active');
  renderJobs();
}

async function loadJobs() {
  ALL_JOBS = await api('/api/jobs');
  renderJobs();
}

function renderJobs() {
  const rows = ALL_JOBS.filter(j => CUR_FILTER === 'ALL' || j.status === CUR_FILTER);
  document.getElementById('feedCount').textContent = `Jobs (${rows.length})`;
  document.getElementById('jobList').innerHTML = rows.map(j => {
    const hi = (j.match_score || 0) >= 75 ? 'high' : '';
    const newTag = j.is_new ? '<span class="jr-score high" style="margin-right:4px;">NEW</span>' : '';
    return `
      <div class="job-row ${j.id === SELECTED_ID ? 'selected' : ''}" onclick="selectJob(${esc(JSON.stringify(j.id))})">
        <div class="jr-top">
          <div class="jr-title">${newTag}${esc(j.title)}</div>
          <span class="jr-score ${hi}">${j.match_score || 0}% · ${esc(j.status)}</span>
        </div>
        <div class="jr-meta">${esc(j.company)} · ${esc(j.location)} · ${esc(j.source)}</div>
        <div class="jr-reason">${esc(j.match_reason)}</div>
        <div class="jr-reason" style="margin-top:4px;font-weight:600;color:var(--muted);">Published: ${esc(j.posted_ago || j.posted || 'Recently')}${j.posted && j.posted_ago && j.posted !== j.posted_ago ? ' (' + esc(j.posted) + ')' : ''}</div>
      </div>
    `;
  }).join('') || '<div style="color:var(--dim);padding:14px;font-size:12.5px;">No jobs yet. Upload your resume or click Find Matching Jobs.</div>';
}

async function selectJob(id) {
  SELECTED_ID = id;
  const j = ALL_JOBS.find(x => x.id === id);
  if (!j) return;
  renderJobs();
  document.getElementById('detailTitle').textContent = j.title;
  document.getElementById('kitBtn').disabled = false;
  document.getElementById('applyBtn').disabled = false;
  const ds = document.getElementById('detailStatus');
  const dn = document.getElementById('detailNotes');
  ds.disabled = false;
  dn.disabled = false;
  ds.value = j.status || 'Discovered';
  dn.value = j.notes || '';
  renderDetail(j);
  renderHrLinks(j);
}

function renderDetail(j) {
  let html = `
    <div class="card-block">
      <div class="card-block-title">Direct Apply Link</div>
      <div style="margin-bottom:8px;word-break:break-all;"><a href="#" onclick="openInBrave(${esc(JSON.stringify(j.url || ''))});return false;" style="color:var(--ink);font-weight:600;">${esc(j.url)}</a></div>
      <div class="card-block-title" style="margin-top:10px;">Overview (${esc(j.company)} · ${esc(j.location)} · ${j.match_score}% Match · Published: ${esc(j.posted_ago || j.posted || 'Recently')})</div>
      <div>${esc(j.match_reason)}</div>
      <div style="margin-top:10px;color:var(--muted);">${esc(j.description)}</div>
    </div>`;
  if (j.kit) {
    const matchSkills = (j.kit.matching_skills || []).map(esc).join(', ') || '—';
    const missSkills = (j.kit.missing_skills || []).map(esc).join(', ') || 'None';
    const qaHtml = (j.kit.interview_qa || []).map(x => `• <b>${esc(x.q)}</b>\n  ${esc(x.a)}`).join('\n\n');
    html += `
      <div class="card-block">
        <div class="card-block-title">Skill Match Breakdown</div>
        <div class="pre"><b>Matching:</b> ${matchSkills}\n<b>To Highlight / Gap:</b> ${missSkills}</div>
      </div>
      <div class="card-block">
        <div class="card-block-title">Tailored Cover Letter (Auto-copied on Apply)</div>
        <div class="pre">${esc(j.kit.cover_letter)}</div>
        <div class="card-block-title" style="margin-top:10px;">Why This Role</div>
        <div>${esc(j.kit.why_this_role)}</div>
      </div>`;
    if (qaHtml) {
      html += `
        <div class="card-block">
          <div class="card-block-title">Interview Prep Q&amp;A</div>
          <div class="pre">${qaHtml}</div>
        </div>`;
    }
  }
  document.getElementById('detailPane').innerHTML = html;
}

const HR_CACHE = {};

async function renderHrLinks(j) {
  const pane = document.getElementById('hrPane');
  pane.innerHTML = '<div class="card-block">HR contact check ho raha hai...</div>';
  const res = HR_CACHE[j.id] || (HR_CACHE[j.id] = await api('/api/hr-contacts?id=' + encodeURIComponent(j.id)));
  if (SELECTED_ID !== j.id) return;
  const row = (label, v) => `<button class="hr-link" onclick="copyText(${esc(JSON.stringify(v))})">${esc(label)}: ${esc(v)} <span>Copy</span></button>`;
  const link = (p, v) => `<div class="hr-link"><a href="${p}:${esc(v)}">${esc(v)}</a></div>`;
  const links = (res.emails || []).map(v => link('mailto', v)).join('') + (res.phones || []).map(v => link('tel', v.replace(/[^+\d]/g, ''))).join('');
  const found = links + (res.emails || []).map(e => row('Email', e)).join('') + (res.phones || []).map(p => row('Phone', p)).join('');
  const missing = [];
  if (!(res.emails || []).length) missing.push('HR email available nahi hai.');
  if (!(res.phones || []).length) missing.push('HR phone number available nahi hai.');
  if (!res.page_read && missing.length) missing.push('(Job page padha nahi ja saka, site par khud bhi dekh lein.)');
  pane.innerHTML = `<div class="card-block"><div class="card-block-title">${esc(j.company)}</div>${missing.map(esc).join('<br>') || 'Job post mein ye contact mile:'}</div>${found}`;
}

async function copyText(txt) {
  try { await navigator.clipboard.writeText(txt); toast('Copied to clipboard'); } catch (e) {}
}

async function generateKit() {
  if (!SELECTED_ID) return;
  const id = SELECTED_ID, btn = document.getElementById('kitBtn');
  btn.disabled = true;
  toast('Drafting cover letter...');
  const res = await api('/api/kit', 'POST', { id }).finally(() => btn.disabled = false);
  if (res.job) {
    const idx = ALL_JOBS.findIndex(x => x.id === id);
    if (idx >= 0) ALL_JOBS[idx] = res.job;
    if (SELECTED_ID !== id) return;
    renderDetail(res.job);
    await copyText(res.job.kit?.cover_letter || '');
  } else {
    toast('Error: ' + (res.error || 'Letter nahi bana'));
  }
}

async function oneTapApply() {
  const j = ALL_JOBS.find(x => x.id === SELECTED_ID);
  if (!j || !j.url) { toast('Is job ka link nahi hai'); return; }
  if (j.kit?.cover_letter) await copyText(j.kit.cover_letter);
  openInBrave(j.url);
  toast('Apply karne ke baad status "Applied" set karein');
}

async function updateSelectedStatus(status) {
  if (!SELECTED_ID) return;
  await api('/api/job-status', 'POST', { id: SELECTED_ID, status });
  await loadJobs();
  toast('Status updated: ' + status);
}

async function updateSelectedNotes(notes) {
  if (!SELECTED_ID) return;
  await api('/api/job-notes', 'POST', { id: SELECTED_ID, notes });
  const j = ALL_JOBS.find(x => x.id === SELECTED_ID);
  if (j) j.notes = notes;
  toast('Notes saved');
}

async function exportCsv() {
  const r = await fetch('/api/export-csv', { headers: { 'X-App-Token': '__APP_TOKEN__' } });
  const blob = await r.blob();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'jobpilot_tracker.csv';
  a.click();
  toast('Exported jobpilot_tracker.csv');
}

let wasSearching = false;
async function pollStatus() {
  try {
    const s = await api('/api/status');
    const sp = document.getElementById('statusPill');
    sp.textContent = s.status;
    sp.className = 'chip ' + (s.searching ? 'ok' : '');
    document.getElementById('searchBtn').disabled = s.searching;
    document.getElementById('refreshBtn').disabled = s.searching;
    if (wasSearching && !s.searching) {
      await loadJobs();
      toast(s.error ? ('Error: ' + s.error) : s.status);
    }
    wasSearching = s.searching;
  } catch (e) {}
}

window.addEventListener('unhandledrejection', () => toast('App se connection nahi hua. JobPilot dobara kholein.'));
loadConfig();
loadJobs();
setInterval(pollStatus, 1200);
setInterval(() => {
  if (document.getElementById('topMode').value === 'tracker') startSearch();
}, 1800000);
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _authorized(self):
        origin = self.headers.get("Origin", "")
        if origin and origin != f"http://127.0.0.1:{PORT}":
            return False
        if self.headers.get("X-App-Token") == APP_TOKEN:
            return True
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        return qs.get("token", [""])[0] == APP_TOKEN

    def _sec_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cache-Control", "no-store")

    def _json(self, data, code=200):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self._sec_headers()
        self.end_headers()
        self.wfile.write(raw)

    def _body(self):
        n = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(n).decode("utf-8")) if n else {}

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path == "/":
            raw = ux.apply(HTML).replace("__APP_TOKEN__", APP_TOKEN).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self._sec_headers()
            self.end_headers()
            self.wfile.write(raw)
        elif path == "/linkedin/callback":
            msg = linkedin_auth.finish(parsed.query)
            raw = f"<meta charset='utf-8'><title>JobPilot</title><h2>{msg}</h2>".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self._sec_headers()
            self.end_headers()
            self.wfile.write(raw)
        elif path == "/favicon.ico" or not path.startswith("/api/"):
            icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jobpilot_icon.ico")
            if path == "/favicon.ico" and os.path.exists(icon):
                code, ctype = 200, "image/x-icon"
                with open(icon, "rb") as f:
                    raw = f.read()
            else:
                code, ctype = 404, "text/html; charset=utf-8"
                raw = b"<title>404 | JobPilot</title><h1>Page nahi mila</h1><p><a href='/'>JobPilot par wapas jayein</a></p>"
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif not self._authorized():
            self._json({"error": "Unauthorized"}, 403)
        elif path == "/api/config":
            cfg = load_cfg()
            cfg["brave_ok"] = browser_link.brave_available()
            cfg["portals"] = sources.portal_search_links(
                cfg.get("roles", ""), cfg.get("location", ""), cfg.get("experience_years", 0)
            )
            self._json(cfg)
        elif path == "/api/jobs":
            self._json(visible_jobs())
        elif path == "/api/status":
            with LOCK:
                self._json(dict(STATE))
        elif path == "/api/hr-contacts":
            jid = urllib.parse.parse_qs(parsed.query).get("id", [""])[0]
            job = next((x for x in tracker.load_jobs() if x["id"] == jid), None)
            self._json(contacts.find_contacts(job) if job else {})
        elif path == "/api/linkedin-account":
            try:
                self._json({"ok": True, "name": linkedin_post.account().get("name", "Aapke")})
            except Exception as e:
                self._json({"ok": False, "error": str(e)})
        elif path == "/api/stats":
            self._json(stats.summary(tracker.load_jobs()))
        elif path == "/api/latest-post":
            self._json(linkedin_post.load_latest_post() or {})
        elif path == "/api/post-media":
            p = linkedin_post.load_latest_post() or {}
            mf = p.get("media_file")
            if not mf or not os.path.exists(mf):
                self.send_error(404)
                return
            ctype = "video/mp4" if mf.endswith(".mp4") else "image/jpeg"
            with open(mf, "rb") as f:
                raw = f.read()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self._sec_headers()
            self.end_headers()
            self.wfile.write(raw)
        elif path == "/api/export-csv":
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(["Title", "Company", "Location", "Source", "Match %", "Status", "Notes", "URL", "Updated"])
            for j in tracker.load_jobs():
                w.writerow([
                    j.get("title", ""), j.get("company", ""), j.get("location", ""),
                    j.get("source", ""), j.get("match_score", 0), j.get("status", ""),
                    j.get("notes", ""), j.get("url", ""), j.get("updated_at", "")
                ])
            raw = buf.getvalue().encode("utf-8-sig")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", "attachment; filename=jobpilot_tracker.csv")
            self.send_header("Content-Length", str(len(raw)))
            self._sec_headers()
            self.end_headers()
            self.wfile.write(raw)
        else:
            self.send_error(404)

    def do_POST(self):
        if not self._authorized():
            self._json({"error": "Unauthorized"}, 403)
            return
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/config":
            save_cfg(self._body())
            self._json({"ok": True})
        elif path == "/api/search":
            self._json({"ok": run_job_search()})
        elif path == "/api/open-brave":
            b = self._body()
            u = b.get("url", "")
            if not (u.startswith("https://") or u.startswith("http://")):
                self._json({"ok": False, "error": "Invalid URL"}, 400)
                return
            self._json({"ok": browser_link.open_in_brave(u)})
        elif path == "/api/job-status":
            b = self._body()
            j = tracker.update_job(b.get("id"), status=b.get("status"))
            self._json({"ok": bool(j), "job": j})
        elif path == "/api/job-notes":
            b = self._body()
            j = tracker.update_job(b.get("id"), notes=b.get("notes", ""))
            self._json({"ok": bool(j), "job": j})
        elif path == "/api/generate-post":
            try:
                b = self._body()
                cfg = load_cfg()
                post = linkedin_post.generate_post(
                    cfg, get_resume_text(cfg),
                    post_type=b.get("post_type", "photo"),
                    topic=b.get("topic", ""),
                )
                self._json({"ok": True, "post": post})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 500)
        elif path == "/api/linkedin-connect":
            b = self._body()
            try:
                url = linkedin_auth.start(b.get("client_id", ""), b.get("client_secret", ""))
                if not browser_link.open_in_brave(url):
                    raise RuntimeError("Brave/Chrome/Edge nahi mila")
                self._json({"ok": True})
            except Exception as e:
                self._json({"ok": False, "error": str(e)})
        elif path == "/api/linkedin-disconnect":
            linkedin_auth.disconnect()
            self._json({"ok": True})
        elif path == "/api/publish-post":
            try:
                text = self._body().get("text", "").strip()
                if not text:
                    raise RuntimeError("Post khali hai")
                self._json({"ok": True, "msg": linkedin_post.publish_via_api(text)})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 500)
        elif path == "/api/open-post-folder":
            os.makedirs(linkedin_post.POSTS_DIR, exist_ok=True)
            os.startfile(linkedin_post.POSTS_DIR)
            self._json({"ok": True})
        elif path == "/api/copy-media":
            p = linkedin_post.load_latest_post() or {}
            mf = p.get("media_file")
            if not mf or not os.path.exists(mf) or os.name != "nt":
                self._json({"ok": False})
                return
            ps = (
                f'Add-Type -AssemblyName System.Windows.Forms,System.Drawing; '
                f'$img = [System.Drawing.Image]::FromFile("{mf}"); '
                f'[System.Windows.Forms.Clipboard]::SetImage($img); '
                f'$img.Dispose()'
            )
            cf = 0x08000000 if os.name == "nt" else 0
            r = subprocess.run(
                ["powershell", "-NoProfile", "-STA", "-Command", ps],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=cf
            )
            self._json({"ok": r.returncode == 0})
        elif path == "/api/save-post-schedule":
            b = self._body()
            enabled = bool(b.get("daily_post_enabled"))
            ptime = b.get("daily_post_time", "09:00")
            ptype = b.get("daily_post_type", "photo")
            save_cfg({"daily_post_enabled": enabled, "daily_post_time": ptime, "daily_post_type": ptype})
            if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(ptime)):
                self._json({"ok": False, "msg": "Time galat hai"}, 400)
                return
            msg = "Morning schedule saved"
            if os.name == "nt":
                if enabled:
                    bat = os.path.join(ROOT_DIR, "daily_post.cmd")
                    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                    cmd = f'"{pyw}" -m jobpilot.daily_post'
                    if getattr(sys, "frozen", False):
                        cmd = f'"{sys.executable}" --daily-post'
                    with open(bat, "w", encoding="utf-8") as f:
                        f.write(f'@echo off\ncd /d "{ROOT_DIR}"\nstart "" {cmd}\n')
                    r = subprocess.run(["schtasks", "/Create", "/TN", "JobPilotDailyPost", "/SC", "DAILY",
                                        "/ST", ptime, "/TR", f'"{bat}"', "/F"], capture_output=True)
                    msg = f"Daily post scheduled at {ptime}" if r.returncode == 0 else "Schedule fail hua"
                else:
                    subprocess.run(["schtasks", "/Delete", "/TN", "JobPilotDailyPost", "/F"], capture_output=True)
                    msg = "Daily morning schedule disabled"
            self._json({"ok": True, "msg": msg})
        elif path == "/api/kit":
            b = self._body()
            cfg = load_cfg()
            jobs = tracker.load_jobs()
            job = next((x for x in jobs if x["id"] == b.get("id")), None)
            if not job:
                self._json({"ok": False}, 404)
                return
            try:
                kit = matcher.generate_application_kit(cfg, get_resume_text(cfg), job)
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 500)
                return
            updated = tracker.update_job(job["id"], kit=kit)
            self._json({"ok": True, "job": updated})
        elif path == "/api/upload-resume":
            try:
                n = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(n)
                ct = self.headers.get("Content-Type", "")
                m = re.search(r"boundary=([^\s;]+)", ct)
                if not m:
                    self._json({"ok": False, "error": "Missing boundary"}, 400)
                    return
                boundary = m.group(1).strip('"').encode()
                parts = raw.split(b"--" + boundary)
                saved_path = None
                for p in parts:
                    if b"filename=" in p and b"\r\n\r\n" in p:
                        hdr, body = p.split(b"\r\n\r\n", 1)
                        body = body.rsplit(b"\r\n", 1)[0]
                        fn_m = re.search(rb'filename="([^"]+)"', hdr)
                        fname = os.path.basename(fn_m.group(1).decode("utf-8", errors="ignore")) if fn_m else "resume.pdf"
                        os.makedirs(RESUMES_DIR, exist_ok=True)
                        saved_path = os.path.join(RESUMES_DIR, fname)
                        with open(saved_path, "wb") as f:
                            f.write(body)
                        break
                if not saved_path:
                    self._json({"ok": False, "error": "No file received"}, 400)
                    return
                txt = resume.extract_text(saved_path)
                cfg = load_cfg()
                info = resume.analyze_resume(txt, cfg.get("model", "gemini-3.5-flash-lite"))
                updates = {
                    "resume_file": saved_path,
                    "resume_summary": info.get("summary", ""),
                    "skills": info.get("skills", []),
                }
                if info.get("experience_years") is not None:
                    updates["experience_years"] = int(float(info["experience_years"]))
                save_cfg(updates)
                self._json({"ok": True, "info": info})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 500)
        else:
            self.send_error(404)


def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


if __name__ == "__main__":
    if is_port_in_use(PORT):
        browser_link.open_app_in_brave(f"http://127.0.0.1:{PORT}")
        sys.exit(0)
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    threading.Timer(0.4, lambda: browser_link.open_app_in_brave(f"http://127.0.0.1:{PORT}")).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
