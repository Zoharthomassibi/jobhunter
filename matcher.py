import io
from pypdf import PdfReader


def extract_text(pdf_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    text = ""
    for page in reader.pages:
        text += (page.extract_text() or "") + "\n"
    return text


def score_job(resume_text: str, job: dict) -> int:
    """Keyword overlap score 0-100."""
    if not resume_text:
        return 0

    resume_words = set(w.lower() for w in resume_text.split() if len(w) > 2)
    job_text = " ".join([
        str(job.get("title", "")),
        str(job.get("description", "")),
        str(job.get("company", "")),
        str(job.get("skills", "")),
    ])
    job_words = set(w.lower() for w in job_text.split() if len(w) > 2)

    if not job_words:
        return 0

    overlap = resume_words & job_words
    score = int(len(overlap) / max(1, len(job_words)) * 100 * 2.5)
    return min(100, max(0, score))
