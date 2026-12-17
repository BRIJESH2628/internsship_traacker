import os
import smtplib
from email.message import EmailMessage


# Read KEY=VALUE lines from a local .env file (if present) without overwriting real environment variables
def load_env_file():
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8") as env_file:
            for raw_line in env_file:
                line = raw_line.strip()
                if line == "" or line.startswith("#") or "=" not in line:
                    continue
                parts = line.split("=", 1)
                variable_name = parts[0].strip()
                variable_value = parts[1].strip()
                if len(variable_value) >= 2:
                    if (variable_value[0] == '"' and variable_value[-1] == '"') or (
                        variable_value[0] == "'" and variable_value[-1] == "'"
                    ):
                        variable_value = variable_value[1:-1]
                if variable_name != "" and variable_name not in os.environ:
                    os.environ[variable_name] = variable_value
    except OSError as error:
        print("Warning: could not read .env file:", error)


# Return True when SMTP settings are available in environment variables
def is_email_configured():
    smtp_host = os.environ.get("SMTP_HOST", "").strip()
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_password = os.environ.get("SMTP_PASSWORD", "").strip()
    return smtp_host != "" and smtp_user != "" and smtp_password != ""


# Send an email using SMTP; if SMTP is not configured, print a local dev notice instead of crashing.
# Returns (was_sent_boolean, status_message).
def send_email(recipient_email, subject, body_text):
    if not is_email_configured():
        print("----------------------------------------")
        print("[LOCAL EMAIL PREVIEW] To:", recipient_email)
        print("Subject:", subject)
        print(body_text)
        print("----------------------------------------")
        return False, "SMTP is not configured yet (printed to server terminal for local testing)."

    smtp_host = os.environ.get("SMTP_HOST", "").strip()
    smtp_port_text = os.environ.get("SMTP_PORT", "587").strip()
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_password = os.environ.get("SMTP_PASSWORD", "").strip()
    smtp_from = os.environ.get("SMTP_FROM", smtp_user).strip()

    try:
        smtp_port = int(smtp_port_text)
    except ValueError:
        smtp_port = 587

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = smtp_from
    message["To"] = recipient_email
    message.set_content(body_text)

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as smtp_server:
            smtp_server.starttls()
            smtp_server.login(smtp_user, smtp_password)
            smtp_server.send_message(message)
        return True, "Email sent."
    except Exception as error:
        print("Email send error:", error)
        return False, "Could not send email: " + str(error)
