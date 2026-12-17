import os
import time
import smtplib
from email.message import EmailMessage
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from matcher import extract_text, score_job
from emailer import send_application

app = FastAPI(
    title="Job Hunter — Automated Job Discovery & Application Pipeline",
    description="Scrape recent jobs, score against resume, and apply in one click.",
    version="1.0.0",
)

STATE = {
    "resume_text": "",
    "jobs": [],
    "applied": set(),
    "scan_config": {
        "search_term": "python developer",
        "location": "India",
        "hours_old": 72,
        "results_wanted": 30,
    },
}


class ApplyRequest(BaseModel):
    job_ids: list[int]


class ScanConfig(BaseModel):
    search_term: str
    location: str = "India"
    hours_old: int = 72
    results_wanted: int = 30


@app.get("/health")
def health():
    return {
        "status": "ok",
        "resume_loaded": bool(STATE["resume_text"]),
        "jobs_count": len(STATE["jobs"]),
        "smtp_configured": bool(os.getenv("SMTP_EMAIL") and os.getenv("SMTP_PASSWORD")),
    }


@app.post("/upload-resume")
async def upload_resume(file: UploadFile = File(...)):
    data = await file.read()
    try:
        text = extract_text(data)
    except Exception as e:
        raise HTTPException(400, f"Failed to parse PDF: {e}")

    if not text.strip():
        raise HTTPException(400, "PDF contains no extractable text")

    STATE["resume_text"] = text
    with open("resume.pdf", "wb") as f:
        f.write(data)

    return {"chars": len(text), "preview": text[:200]}


@app.post("/scan")
def scan_jobs(config: ScanConfig = None):
    from jobspy_enhanced import scrape_jobs

    cfg = config or ScanConfig(**STATE["scan_config"])
    STATE["scan_config"] = cfg.model_dump()

    try:
        jobs_df = scrape_jobs(
            site_name=["linkedin", "indeed", "naukri"],
            search_term=cfg.search_term,
            location=cfg.location,
            results_wanted=cfg.results_wanted,
            hours_old=cfg.hours_old,
        )
    except Exception as e:
        raise HTTPException(500, f"Scrape failed: {e}")

    if jobs_df is None or jobs_df.empty:
        STATE["jobs"] = []
        return {"count": 0}

    results = []
    for i, row in enumerate(jobs_df.to_dict("records")):
        row = {k: ("" if v is None else v) for k, v in row.items()}
        row["id"] = i
        row["score"] = score_job(STATE["resume_text"], row)
        row["email"] = row.get("email") or ""
        results.append(row)

    results.sort(key=lambda x: x["score"], reverse=True)
    STATE["jobs"] = results
    return {"count": len(results)}


@app.get("/jobs")
def list_jobs():
    return [
        {
            "id": j["id"],
            "title": j.get("title", ""),
            "company": j.get("company", ""),
            "location": j.get("location", ""),
            "site": j.get("site", ""),
            "job_url": j.get("job_url", ""),
            "score": j["score"],
            "email": j.get("email", ""),
            "applied": j["id"] in STATE["applied"],
        }
        for j in STATE["jobs"]
    ]


@app.post("/test-email")
def test_email():
    sender = os.getenv("SMTP_EMAIL")
    password = os.getenv("SMTP_PASSWORD")
    if not sender or not password:
        raise HTTPException(400, "SMTP_EMAIL or SMTP_PASSWORD not set in environment")
    try:
        msg = EmailMessage()
        msg["Subject"] = "Job Hunter — SMTP Test"
        msg["From"] = sender
        msg["To"] = sender
        msg.set_content("SMTP is working! Your Job Hunter can send emails.")
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(sender, password)
            smtp.send_message(msg)
        return {"status": "sent", "to": sender}
    except Exception as e:
        raise HTTPException(500, f"SMTP failed: {e}")


@app.post("/apply")
def apply_jobs(req: ApplyRequest):
    if not STATE["resume_text"]:
        raise HTTPException(400, "Upload resume first")

    sent, open_urls, skipped = [], [], []
    for jid in req.job_ids:
        if jid in STATE["applied"]:
            continue
        job = next((j for j in STATE["jobs"] if j["id"] == jid), None)
        if not job:
            continue

        email = (job.get("email") or "").strip()
        url = (job.get("job_url") or "").strip()

        if email and "@" in email:
            try:
                send_application(
                    email,
                    job.get("company", "there"),
                    job.get("title", "Role"),
                    "resume.pdf",
                )
                STATE["applied"].add(jid)
                sent.append(jid)
            except Exception as e:
                skipped.append({"id": jid, "reason": str(e)})
        elif url:
            STATE["applied"].add(jid)
            open_urls.append({"id": jid, "url": url})
        else:
            skipped.append({"id": jid, "reason": "no email and no job url"})

    return {
        "sent": sent,
        "open_urls": open_urls,
        "skipped": skipped,
        "total_applied": len(STATE["applied"]),
    }


@app.get("/", response_class=HTMLResponse)
def root():
    return HTML_PAGE


HTML_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Job Hunter — Automated Applications</title>
<meta name="viewport" content="width=device-width, initial-scale=1" />
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600&display=swap" rel="stylesheet">
<style>
  :root{--bg:#0B0E14;--surface:#121722;--surface-2:#182030;--border:#242C3D;--text:#E6EAF2;--muted:#8A93A6;--accent:#4C7DFF;--green:#2ECC8F;--amber:#F4B740;--red:#FF5C6C}
  *{box-sizing:border-box;margin:0;padding:0}
  body{background:var(--bg);color:var(--text);font-family:'Inter',system-ui,sans-serif;padding:28px;max-width:1300px;margin:0 auto}
  .mono{font-family:'JetBrains Mono',monospace}
  header{padding-bottom:18px;border-bottom:1px solid var(--border);margin-bottom:22px;display:flex;justify-content:space-between;align-items:flex-end}
  .eyebrow{font-size:.72rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);font-weight:600}
  h1{font-size:1.45rem;font-weight:700;margin-top:2px}
  .grid{display:grid;grid-template-columns:360px 1fr;gap:18px}
  .panel{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px;margin-bottom:18px}
  .panel-title{font-size:.78rem;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:600;margin-bottom:12px}
  .field{margin-bottom:12px}
  .field label{display:block;font-size:.7rem;color:var(--muted);margin-bottom:4px;text-transform:uppercase;letter-spacing:.04em}
  .field input{width:100%;background:var(--surface-2);border:1px solid var(--border);color:var(--text);border-radius:8px;padding:8px 10px;font-size:.85rem}
  .btn{background:var(--accent);color:#fff;border:none;border-radius:8px;padding:9px 16px;font-size:.82rem;font-weight:600;cursor:pointer;transition:.15s}
  .btn:hover{filter:brightness(1.1)}
  .btn:disabled{opacity:.5;cursor:not-allowed}
  .btn-green{background:var(--green)}
  .btn-ghost{background:transparent;border:1px solid var(--border);color:var(--text)}
  .btn-ghost:hover{border-color:var(--accent)}
  .job-card{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:14px 16px;margin-bottom:10px;display:flex;justify-content:space-between;gap:14px;align-items:center;transition:.15s}
  .job-card:hover{border-color:var(--accent)}
  .job-title{font-weight:600;font-size:.95rem}
  .job-meta{font-size:.75rem;color:var(--muted);margin-top:4px;font-family:'JetBrains Mono',monospace}
  .job-meta a{color:var(--accent);text-decoration:none}
  .score{font-family:'JetBrains Mono',monospace;font-size:1.15rem;font-weight:600;color:var(--green);min-width:48px;text-align:right}
  .score.low{color:var(--amber)}
  .job-actions{display:flex;align-items:center;gap:12px}
  .checkbox{width:18px;height:18px;cursor:pointer}
  .toast{position:fixed;bottom:24px;right:24px;background:var(--surface-2);border:1px solid var(--border);border-left:3px solid var(--green);padding:12px 16px;border-radius:10px;font-size:.82rem;max-width:360px;opacity:0;transition:.25s;z-index:1000}
  .toast.show{opacity:1}
  .toast.err{border-left-color:var(--red)}
  .status{font-size:.8rem;color:var(--muted);margin-top:8px;line-height:1.4}
  @media(max-width:900px){.grid{grid-template-columns:1fr}}
</style>
</head>
<body>
<header>
  <div>
    <div class="eyebrow">Automated Job Discovery & Application</div>
    <h1>Job Hunter</h1>
  </div>
  <div class="mono" style="font-size:.75rem;color:var(--muted)">FastAPI · JobSpy · SMTP</div>
</header>

<div class="grid">
  <div>
    <div class="panel">
      <div class="panel-title">1. Upload Resume</div>
      <input type="file" id="resume" accept=".pdf" style="display:none" onchange="uploadResume()" />
      <button class="btn btn-ghost" style="width:100%" onclick="document.getElementById('resume').click()">Choose PDF…</button>
      <div id="resume-status" class="status"></div>
    </div>

    <div class="panel">
      <div class="panel-title">2. Scan Jobs</div>
      <div class="field">
        <label>Search term</label>
        <input id="search-term" value="python developer" />
      </div>
      <div class="field">
        <label>Location</label>
        <input id="location" value="India" />
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
        <div class="field">
          <label>Hours old</label>
          <input id="hours-old" type="number" value="72" />
        </div>
        <div class="field">
          <label>Results</label>
          <input id="results" type="number" value="30" />
        </div>
      </div>
      <button class="btn" style="width:100%" id="scan-btn" onclick="scanJobs()">Scan Jobs</button>
      <div id="scan-status" class="status"></div>
    </div>

    <div class="panel">
      <div class="panel-title">3. Apply</div>
      <button class="btn btn-green" style="width:100%;margin-bottom:8px" id="apply-all-btn" onclick="applySelected()">Apply to Selected</button>
      <button class="btn btn-ghost" style="width:100%;margin-bottom:8px" onclick="testEmail()">Send Test Email to Myself</button>
      <div class="status" id="apply-status"></div>
      <div class="status" style="margin-top:10px">
        Jobs with an email get emailed with your resume. Jobs without an email will open their application link in a new tab.
      </div>
    </div>
  </div>

  <div>
    <div class="panel">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
        <div class="panel-title" style="margin:0">Open Positions <span id="job-count" class="mono"></span></div>
        <div style="display:flex;gap:8px">
          <button class="btn btn-ghost" style="padding:4px 10px;font-size:.75rem" onclick="selectAll()">Select All</button>
          <button class="btn btn-ghost" style="padding:4px 10px;font-size:.75rem" onclick="selectNone()">Clear</button>
        </div>
      </div>
      <div id="jobs" style="min-height:100px"><div style="color:var(--muted);font-size:.85rem">No jobs yet. Upload resume and scan.</div></div>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
let jobs = [];

function toast(msg, isErr=false){
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.toggle('err', isErr);
  t.classList.add('show');
  setTimeout(()=>t.classList.remove('show'), 3200);
}

function escapeHtml(s){
  return String(s || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

async function uploadResume(){
  const file = document.getElementById('resume').files[0];
  if(!file) return;
  const status = document.getElementById('resume-status');
  status.textContent = 'Uploading and parsing…';
  const fd = new FormData();
  fd.append('file', file);
  try{
    const r = await fetch('/upload-resume', {method:'POST', body: fd});
    const data = await r.json();
    if(!r.ok) throw new Error(data.detail || 'Upload failed');
    status.textContent = `✓ Parsed ${data.chars} characters from ${file.name}`;
    toast('Resume uploaded');
  }catch(e){
    status.textContent = 'Error: ' + e.message;
    toast('Resume upload failed', true);
  }
}

async function scanJobs(){
  const btn = document.getElementById('scan-btn');
  const status = document.getElementById('scan-status');
  btn.disabled = true;
  status.textContent = 'Scanning LinkedIn, Indeed, Naukri… (may take 20-40s)';
  try{
    const r = await fetch('/scan', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({
        search_term: document.getElementById('search-term').value,
        location: document.getElementById('location').value,
        hours_old: parseInt(document.getElementById('hours-old').value),
        results_wanted: parseInt(document.getElementById('results').value)
      })
    });
    const data = await r.json();
    if(!r.ok) throw new Error(data.detail || 'Scan failed');
    status.textContent = `✓ Found ${data.count} jobs`;
    await loadJobs();
    toast(`Found ${data.count} jobs`);
  }catch(e){
    status.textContent = 'Error: ' + e.message;
    toast('Scan failed', true);
  }
  btn.disabled = false;
}

async function loadJobs(){
  try{
    const r = await fetch('/jobs');
    jobs = await r.json();
    renderJobs();
  }catch(e){
    toast('Failed to load jobs', true);
  }
}

function renderJobs(){
  const container = document.getElementById('jobs');
  const countEl = document.getElementById('job-count');
  countEl.textContent = jobs.length ? `(${jobs.length})` : '';
  if(!jobs.length){
    container.innerHTML = '<div style="color:var(--muted);font-size:.85rem">No jobs yet. Upload resume and scan.</div>';
    return;
  }
  container.innerHTML = jobs.map(j => {
    const scoreCls = j.score >= 50 ? '' : 'low';
    const urlLink = j.job_url ? `<a href="${escapeHtml(j.job_url)}" target="_blank">View posting ↗</a>` : '';
    const contact = j.email ? `📧 ${escapeHtml(j.email)}` : (j.job_url ? '🔗 Apply via link' : '⚠ No contact');
    const checked = j.applied ? 'checked disabled' : '';
    const appliedTag = j.applied ? ' <span style="color:var(--green);font-size:.72rem">· APPLIED</span>' : '';
    return `
      <div class="job-card">
        <div style="flex:1">
          <div class="job-title">${escapeHtml(j.title)}${appliedTag}</div>
          <div class="job-meta">${escapeHtml(j.company)} · ${escapeHtml(j.location || '—')} · ${escapeHtml(j.site || '')} · ${contact} ${urlLink}</div>
        </div>
        <div class="job-actions">
          <div class="score ${scoreCls}">${j.score}%</div>
          <input type="checkbox" class="checkbox job-check" value="${j.id}" ${checked} />
        </div>
      </div>`;
  }).join('');
}

function selectAll(){
  document.querySelectorAll('.job-check:not(:disabled)').forEach(c => c.checked = true);
}

function selectNone(){
  document.querySelectorAll('.job-check').forEach(c => c.checked = false);
}

async function testEmail(){
  const status = document.getElementById('apply-status');
  status.textContent = 'Sending test email…';
  try{
    const r = await fetch('/test-email', {method:'POST'});
    const data = await r.json();
    if(!r.ok) throw new Error(data.detail || 'Test failed');
    status.textContent = `✓ Test email sent to ${data.to}. Check your inbox.`;
    toast('Test email sent');
  }catch(e){
    status.textContent = 'SMTP Error: ' + e.message;
    toast('SMTP failed: ' + e.message, true);
  }
}

async function applySelected(){
  const ids = [...document.querySelectorAll('.job-check:checked:not(:disabled)')].map(c => parseInt(c.value));
  if(!ids.length){ toast('Select at least one job', true); return; }
  const btn = document.getElementById('apply-all-btn');
  const status = document.getElementById('apply-status');
  btn.disabled = true;
  status.textContent = `Processing ${ids.length} application(s)…`;
  try{
    const r = await fetch('/apply', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({job_ids: ids})
    });
    const data = await r.json();
    if(!r.ok) throw new Error(data.detail || 'Apply failed');

    data.open_urls.forEach(item => {
      window.open(item.url, '_blank');
    });

    status.textContent = `✓ Emailed ${data.sent.length} · Opened ${data.open_urls.length} application pages · Skipped ${data.skipped.length}`;
    toast(`Emailed ${data.sent.length}, opened ${data.open_urls.length}`);
    await loadJobs();
  }catch(e){
    status.textContent = 'Error: ' + e.message;
    toast('Apply failed', true);
  }
  btn.disabled = false;
}
</script>
</body>
</html>
"""
