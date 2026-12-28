"""Extra UI: dark mode, search, menu, footer, FAQ, print styles."""
CSS = r"""<style>
body.dark{color-scheme:dark;--bg:#2a3139;--surface:#1a1f25;--subtle:#222931;--border:#353e49;--ink:#e7ebf0;--muted:#bac4ce;--dim:#97a2ae;--accent:#3d78c2}
body.dark .seg button.active,body.dark .job-row.selected{background:#25364d;color:var(--ink)}
body.dark .jr-score.high{color:#6fd08f}.hr-link a{color:var(--accent)}body.dark .toast{color:#111}
textarea,select{background:var(--surface);color:var(--ink)}
#stats{display:flex;gap:18px;align-items:flex-end;flex-wrap:wrap;padding:6px 20px;font-size:13px;background:var(--surface);border-bottom:1px solid var(--border)}
#stats span{display:inline-flex;gap:4px;align-items:flex-end}#stats i{width:12px;background:var(--accent)}
html,body{max-width:100%;overflow-x:hidden}
.skip{position:absolute;left:-999px}.skip:focus{left:8px;top:8px;background:var(--surface);padding:8px;z-index:30}
.brand{cursor:pointer}#menuBtn{display:none}
.btn,.job-row,.hr-link,.seg button{transition:background .12s,filter .12s}
.chip.ok::before,.busy::before{content:"";display:inline-block;width:11px;height:11px;margin-right:6px;border:2px solid;border-right-color:transparent;border-radius:50%;animation:spin .8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
#q{margin:8px 16px;padding:7px 10px;border:1px solid var(--border);border-radius:6px;background:var(--surface)}
.bad{border-color:#c0392b!important}
#updated{font-size:12px;color:var(--dim);padding:0 16px 6px}
@media(max-width:900px){#menuBtn{display:inline-flex}body:not(.menu) .hdr-right,body:not(.menu) .toolbar{display:none!important}.field{flex:1 1 140px}textarea{min-height:260px}}
@media print{.header,.toolbar,#q,.footer-bar,.btn,.seg,.toast{display:none!important}body{height:auto;overflow:visible;background:#fff;color:#000}.workspace{display:block}.scroll-col{overflow:visible;max-height:none}}
</style>"""

BODY = r"""<script>
const jobList = document.getElementById('jobList');
const store = (k, v) => { try { return v === undefined ? localStorage.getItem(k) : localStorage.setItem(k, v); } catch (e) { return null; } };
document.body.classList.toggle('dark', store('theme') === 'dark');
function toggleDark() { store('theme', document.body.classList.toggle('dark') ? 'dark' : 'light'); }
const baseRender = renderJobs;
renderJobs = function () {
  const y = jobList.scrollTop;
  baseRender();
  const q = document.getElementById('q').value.toLowerCase();
  jobList.querySelectorAll('.job-row').forEach(r => r.style.display = r.textContent.toLowerCase().includes(q) ? '' : 'none');
  jobList.scrollTop = y;
  const last = ALL_JOBS.map(j => j.updated_at || '').sort().pop();
  document.getElementById('updated').textContent = last ? 'Jobs last updated: ' + last : '';
};
const baseView = switchView;
switchView = function (v, btn) {
  baseView(v, btn);
  document.title = (v === 'post' ? 'LinkedIn post' : 'Jobs') + ' | JobPilot';
};
const baseDetail = renderDetail;
renderDetail = function (j) {
  baseDetail(j);
  const b = document.createElement('button');
  b.className = 'btn'; b.textContent = 'Copy job link'; b.onclick = () => copyText(j.url || '');
  document.getElementById('detailPane').prepend(b);
};
const li = document.createElement('div');
li.className = 'card-block';
li.innerHTML = `<div class="card-block-title">LinkedIn account</div>
  <p id="liState">Checking...</p>
  <div class="field" id="liKeys"><input id="liId" placeholder="Client ID"><input id="liSecret" type="password" placeholder="Client Secret"></div>
  <details><summary>Client ID kahan se milega?</summary>linkedin.com/developers/apps par apni app ke Auth tab se. Wahin Redirect URL mein ye jodein: <b>http://localhost:8766/linkedin/callback</b></details>
  <button class="btn btn-dark" id="liConnect">Connect with LinkedIn</button>
  <button class="btn" id="liOff" hidden>Disconnect</button>`;
document.querySelector('#postView .scroll-col').prepend(li);
const el = id => document.getElementById(id);
async function liRefresh() {
  const r = await api('/api/linkedin-account');
  el('liState').textContent = r.ok ? 'Connected: ' + r.name : r.error;
  el('liKeys').hidden = el('liConnect').hidden = r.ok;
  el('liKeys').style.display = r.ok ? 'none' : '';
  el('liOff').hidden = !r.ok;
}
el('liConnect').onclick = async () => {
  const r = await api('/api/linkedin-connect', 'POST', { client_id: el('liId').value, client_secret: el('liSecret').value });
  toast(r.ok ? 'Browser mein LinkedIn par Allow dabayein' : r.error);
  el('liSecret').value = '';
};
el('liOff').onclick = async () => {
  if (!confirm('LinkedIn disconnect karein?')) return;
  await api('/api/linkedin-disconnect', 'POST');
  liRefresh();
};
window.addEventListener('focus', liRefresh);
el('viewPostBtn').addEventListener('click', liRefresh);
const bar = document.createElement('div');
bar.id = 'stats';
document.querySelector('.workspace').before(bar);
async function loadStats() {
  const s = await api('/api/stats');
  const max = Math.max(1, ...s.weeks);
  const bars = s.weeks.map((n, i) => `<span title="${i === 3 ? 'Is hafte' : (3 - i) + ' hafte pehle'}: ${n}"><i style="height:${2 + 22 * n / max}px"></i>${n}</span>`).join('');
  bar.innerHTML = `<b>Applied: ${s.applied}</b><b>Response rate: ${s.rate}% (${s.responded})</b><span>Pichhle 4 hafte:</span>${bars}`;
}
const statusSave = updateSelectedStatus;
updateSelectedStatus = async function (...a) { await statusSave(...a); loadStats(); };
loadStats();
const baseSave = saveAndSearch;
saveAndSearch = async function () {
  const bad = ['cfg_roles', 'cfg_loc'].map(i => document.getElementById(i)).filter(e => { e.classList.toggle('bad', !e.value.trim()); return !e.value.trim(); });
  if (bad.length) { toast('Job role aur location bharna zaroori hai'); return; }
  await baseSave();
  toast('Settings save ho gayi');
};
</script>
"""


def apply(page):
    page = page.replace("</head>", CSS + "</head>").replace("</body>", BODY + "</body>")
    page = page.replace("<title>JobPilot — Career Desk</title>",
                        '<title>Jobs | JobPilot</title>\n<link rel="icon" href="/favicon.ico" />')
    page = page.replace('<header class="header">', '<a class="skip" href="#jobList">Skip to content</a>\n  <header class="header">')
    page = page.replace('<div class="brand">', '<div class="brand" role="button" tabindex="0" onclick="switchView(\'jobs\', document.getElementById(\'viewJobsBtn\'))">')
    page = page.replace('<div class="hdr-right">', '<button class="btn" id="menuBtn" onclick="document.body.classList.toggle(\'menu\')">Menu</button>\n    <div class="hdr-right">\n      <button class="btn" onclick="toggleDark()">Dark mode</button>')
    page = page.replace('<div class="scroll-col" id="jobList">', '<input id="q" type="search" placeholder="Jobs ya company search karein" oninput="renderJobs()" />\n      <div id="updated"></div>\n      <div class="scroll-col" id="jobList">')
    return page
