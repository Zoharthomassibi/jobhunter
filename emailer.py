import os
import smtplib
import time
from email.message import EmailMessage


def send_application(to_email: str, company: str, job_title: str, resume_path: str = "resume.pdf"):
    sender = os.getenv("SMTP_EMAIL")
    password = os.getenv("SMTP_PASSWORD")

    if not sender or not password:
        raise RuntimeError("SMTP_EMAIL and SMTP_PASSWORD must be set")

    msg = EmailMessage()
    msg["Subject"] = f"Application for {job_title} — {company}"
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(
        f"Hi {company} hiring team,\n\n"
        f"I'm writing to apply for the {job_title} role. "
        f"My resume is attached for your consideration.\n\n"
        f"Best regards,\n"
        f"Zohar Thomas Sibi\n"
        f"zoharthomassibi@gmail.com\n"
        f"+91 8590721409"
    )

    try:
        with open(resume_path, "rb") as f:
            msg.add_attachment(
                f.read(),
                maintype="application",
                subtype="pdf",
                filename="Zohar_Thomas_Sibi_Resume.pdf",
            )
    except FileNotFoundError:
        pass

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(sender, password)
        smtp.send_message(msg)

    # Rate limit: avoid Gmail spam flags
    time.sleep(2)
