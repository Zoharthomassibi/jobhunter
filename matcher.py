import io
from pypdf import PdfReader

def extract_text(pdf_bytes):
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return " ".join((page.extract_text() or "") for page in reader.pages)

def score_job(resume_text, job):
    """Simple keyword overlap score 0-100."""
    resume_words = set(resume_text.lower().split())
    job_text = f"{job.get('title','')} {job.get('description','')} {job.get('company','')}".lower()
    job_words = set(job_text.split())
    
    if not job_words:
        return 0
    
    overlap = resume_words & job_words
    # Weight by how many resume keywords appear in the job
    score = min(100, int(len(overlap) / max(1, len(resume_words)) * 100 * 1.5))
    return score
