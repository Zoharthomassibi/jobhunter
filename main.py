import os, io, json
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from jobspy_enhanced import scrape_jobs
from matcher import extract_text, score_job
from emailer import send_application

app = FastAPI(title="Job Hunter")

# In-memory state (fine for a portfolio demo)
STATE = {"resume_text": "", "jobs": [], "applied": set()}

class ApplyRequest(BaseModel):
    job_ids: list[int]

@app.post("/upload-resume")
async def upload_resume(file: UploadFile = File(...)):
    data = await file.read()
    STATE["resume_text"] = extract_text(data)
    with open("resume.pdf", "wb") as f:
        f.write(data)
    return {"chars": len(STATE["resume_text"])}

@app.post("/scan")
def scan_jobs():
    jobs = scrape_jobs(
        site_name=["linkedin", "indeed", "naukri"],
        search_term="python developer",
        location="India",
        results_wanted=50,
        hours_old=72,
    )
    results = []
    for i, row in enumerate(jobs.to_dict("records")):
        row["id"] = i
        row["score"] = score_job(STATE["resume_text"], row)
        results.append(row)
    results.sort(key=lambda x: x["score"], reverse=True)
    STATE["jobs"] = results
    return {"count": len(results)}

@app.post("/apply")
def apply_jobs(req: ApplyRequest):
    sent, failed = [], []
    for jid in req.job_ids:
        job = next((j for j in STATE["jobs"] if j["id"] == jid), None)
        if not job:
            continue
        email = job.get("email") or job.get("company_url")  # fallback
        if not email:
            failed.append({"id": jid, "reason": "no contact email"})
            continue
        try:
            send_application(email, job.get("company",""), job.get("title",""), "resume.pdf")
            STATE["applied"].add(jid)
            sent.append(jid)
        except Exception as e:
            failed.append({"id": jid, "reason": str(e)})
    return {"sent": sent, "failed": failed}

@app.get("/", response_class=HTMLResponse)
def root():
    return HTML_PAGE

HTML_PAGE = """... dashboard HTML ..."""
