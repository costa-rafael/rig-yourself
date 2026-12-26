"""Notificação nativa (macOS ou Windows) + email diário.

Email uses Gmail SMTP with an *App Password* (not your normal password).
Put these in a .env file in the project root (never commit it):

    PCB_EMAIL_TO=you@gmail.com
    PCB_SMTP_USER=you@gmail.com
    PCB_SMTP_PASS=xxxx xxxx xxxx xxxx     # https://myaccount.google.com/apppasswords
    PCB_SMTP_HOST=smtp.gmail.com          # optional
    PCB_SMTP_PORT=465                     # optional
"""
from __future__ import annotations

import html
import logging
import os
import smtplib
import subprocess
import sys
from datetime import date
from email.message import EmailMessage
from pathlib import Path

from .models import CATEGORIES

log = logging.getLogger("pcbuilder.notify")
ROOT = Path(__file__).resolve().parent.parent


def _load_env() -> None:
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


# Windows: balloon tip via PowerShell. Title and text go in env vars, never into the script string.
_WIN_TOAST = """
Add-Type -AssemblyName System.Windows.Forms
$n = New-Object System.Windows.Forms.NotifyIcon
$n.Icon = [System.Drawing.SystemIcons]::Information
$n.BalloonTipTitle = $env:PCB_NOTIF_TITLE
$n.BalloonTipText = $env:PCB_NOTIF_TEXT
$n.Visible = $true
$n.ShowBalloonTip(10000)
Start-Sleep -Seconds 6
$n.Dispose()
"""


def desktop_notification(title: str, text: str) -> None:
    """Notificação nativa: macOS (osascript) ou Windows (balão via PowerShell)."""
    try:
        if sys.platform == "darwin":
            # pass values as argv so nothing in a product title is interpreted by AppleScript
            script = ('on run argv\n display notification (item 2 of argv) with title (item 1 of argv) '
                      'sound name "Glass"\nend run')
            subprocess.run(["osascript", "-e", script, title, text], check=False, timeout=10)
        elif sys.platform == "win32":
            env = dict(os.environ, PCB_NOTIF_TITLE=title, PCB_NOTIF_TEXT=text)
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", _WIN_TOAST],
                           env=env, check=False, timeout=30,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as e:
        log.warning("notification failed: %s", e)


def render_email(deals: list[dict], limit: int = 25) -> str:
    rows = []
    for d in deals[:limit]:
        cond = "Usado" if d["condition"] == "used" else "Novo"
        rows.append(
            f"<tr><td>{html.escape(CATEGORIES.get(d['category'], d['category']))}</td>"
            f"<td><a href=\"{html.escape(d['url'])}\">{html.escape(d['title'])}</a><br>"
            f"<small>{html.escape(d['source'])} · {cond}"
            f"{' · ' + html.escape(d['location']) if d.get('location') else ''}</small></td>"
            f"<td style='text-align:right'><b>{d['price']:.2f}€</b></td>"
            f"<td><small>{'<br>'.join(html.escape(r) for r in d['reasons'])}</small></td></tr>")
    return (
        "<div style='font-family:-apple-system,Helvetica,Arial,sans-serif'>"
        f"<h2>Oportunidades Rig Yourself — {date.today():%d/%m/%Y}</h2>"
        f"<p>{len(deals)} oportunidades encontradas. Top {min(limit, len(deals))}:</p>"
        "<table cellpadding='6' style='border-collapse:collapse' border='1'>"
        "<tr><th>Peça</th><th>Anúncio</th><th>Preço</th><th>Porquê</th></tr>"
        + "".join(rows) + "</table>"
        "<p><small>Abre a app em http://localhost:8765 para ver tudo e montar o PC.</small></p></div>")


def send_email(subject: str, body_html: str) -> bool:
    _load_env()
    to, user, pw = (os.environ.get(k) for k in ("PCB_EMAIL_TO", "PCB_SMTP_USER", "PCB_SMTP_PASS"))
    if not (to and user and pw):
        log.info("email not configured (.env) — skipping")
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    msg.set_content("Abre este email num cliente com HTML.")
    msg.add_alternative(body_html, subtype="html")
    host = os.environ.get("PCB_SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("PCB_SMTP_PORT", "465"))
    try:
        with smtplib.SMTP_SSL(host, port, timeout=30) as s:
            s.login(user, pw)
            s.send_message(msg)
        return True
    except Exception as e:
        log.error("email failed: %s", e)
        return False


def send_daily(deals: list[dict]) -> None:
    if not deals:
        desktop_notification("Rig Yourself", "Sem oportunidades novas hoje.")
        return
    top = deals[0]
    desktop_notification(
        f"Rig Yourself: {len(deals)} oportunidades",
        f"Top: {top['title'][:60]} — {top['price']:.0f}€ ({top['source']})")
    send_email(f"{len(deals)} oportunidades Rig Yourself — {date.today():%d/%m}", render_email(deals))
