# Job Hunter — Automated Job Discovery & Application Pipeline

🔗 **Live App:** https://job-hunter-xxxx.onrender.com/  
📘 **API Docs:** https://job-hunter-xxxx.onrender.com/docs  
❤️ **Health:** https://job-hunter-xxxx.onrender.com/health

> Free tier note: first request after inactivity may take ~50 seconds to wake.

## What it does

1. Upload your resume (PDF)
2. Scan recent jobs from LinkedIn, Indeed, Naukri (last 72h)
3. Jobs are scored against your resume by keyword overlap
4. Select jobs (or select all) and click Apply — sends personalized emails with your resume attached

## Tech Stack

Python · FastAPI · JobSpy · pypdf · smtplib · Docker · Render

## Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/upload-resume` | Upload and parse resume PDF |
| POST | `/scan` | Scrape jobs and score against resume |
| GET | `/jobs` | List scored jobs |
| POST | `/apply` | Send applications for selected jobs |
| GET | `/health` | Health check |

## Notes

- Only jobs that expose a contact email can be auto-emailed; others are skipped.
- Gmail app password required (not your regular password).
- Rate-limited to ~2s per email to avoid spam flags.
