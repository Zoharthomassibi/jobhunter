import os, smtplib
from email.message import EmailMessage

def send_application(to_email, company, job_title, resume_path):
    sender = os.getenv("SMTP_EMAIL")
    password = os.getenv("SMTP_PASSWORD")
    
    msg = EmailMessage()
    msg["Subject"] = f"Application for {job_title} — {company}"
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(
        f"Hi {company} team,\n\n"
        f"I'm writing to apply for the {job_title} role. "
        f"My resume is attached.\n\n"
        f"Best regards,\nZohar Thomas Sibi"
    )
    
    with open(resume_path, "rb") as f:
        msg.add_attachment(
            f.read(),
            maintype="application",
            subtype="pdf",
            filename="Zohar_Thomas_Sibi_Resume.pdf"
        )
    
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(sender, password)
        smtp.send_message(msg)
