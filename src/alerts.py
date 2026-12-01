
import logging
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

from dotenv import load_dotenv
from winotify import Notification, audio

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

logger = logging.getLogger("habitiq.alerts")


def send_desktop_alert(status, message):
    """Show a Windows notification for a non-successful ETL run."""
    try:
        notification = Notification(
            app_id="HabitIQ",
            title=f"HabitIQ Pipeline: {status}",
            msg=message[:250] or "The ETL pipeline needs attention.",
            duration="long",
        )
        notification.set_audio(audio.Default, loop=False)
        notification.show()
        logger.info("Desktop alert sent.")
    except Exception:
        logger.exception("Could not send desktop alert.")


def send_email_alert(status, message, run_time):
    """Send an email describing a non-successful ETL run."""
    username = os.getenv("MAIL_USERNAME")
    password = os.getenv("MAIL_APP_PASSWORD")
    recipient = os.getenv("ALERT_EMAIL_TO")

    if not all([username, password, recipient]):
        logger.error("Email alert skipped: required MAIL settings are missing.")
        return

    email = EmailMessage()
    email["Subject"] = f"[HabitIQ] Pipeline {status}"
    email["From"] = username
    email["To"] = recipient
    email.set_content(
        f"""HabitIQ ETL Pipeline Alert

Status: {status}
Run time: {run_time}

Reason:
{message}

Please inspect the ETL logs and run the health check.

Project: {ROOT}
"""
    )

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as smtp:
            smtp.login(username, password)
            smtp.send_message(email)
        logger.info("Email alert sent to %s.", recipient)
    except Exception:
        logger.exception("Could not send email alert.")


def send_failure_alert(status, message, run_time):
    """Send both alerts for BLOCKED or FAILED pipeline runs."""
    if status not in {"BLOCKED", "FAILED"}:
        return

    send_desktop_alert(status, message)
    send_email_alert(status, message, run_time)
