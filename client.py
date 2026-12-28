import email, smtplib, imaplib
import os, ssl
from email import policy
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from time import perf_counter
from notification_server import notify

HOSTS = ("127.0.0.1", "127.0.0.2")
SMTP, IMAP = 465, 993
if os.getenv("LAB_HIGH_PORTS") == "1":
    SMTP, IMAP = 1465, 1993
TLS = ssl.create_default_context()

def send_email(sender, password, recipient, subject, body, host=HOSTS[0]):
    start = perf_counter()
    try:
        require_host(host)
        fields = [sender, password, recipient, subject.strip(), body.strip()]
        if not all(fields):
            raise ValueError("Fill in all five fields.")
        if len(subject) > 140 or len(body.encode("utf-8")) > 40_000:
            raise ValueError("Subject or message is too long.")

        message = MIMEMultipart()
        message["From"] = sender
        message["To"] = recipient
        message["Subject"] = subject
        message.attach(MIMEText(body, "plain", "utf-8"))

        with smtplib.SMTP_SSL(host, SMTP, context=TLS, timeout=8,
                              local_hostname="client.lab.test") as server:
            server.login(sender, password, initial_response_ok=False)
            server.send_message(message, sender, [recipient])
    except smtplib.SMTPAuthenticationError:
        return finish("Email Sending Failed", start, "Check email and password.")
    except smtplib.SMTPRecipientsRefused:
        return finish("Email Sending Failed", start, "Unknown test recipient.")
    except (OSError, ValueError, TypeError, email.errors.MessageError) as error:
        return finish("Email Sending Failed", start, error)
    return finish("Email Sent Successfully", start)

def receive_email(address, password, host=HOSTS[0], previous=None):
    start = perf_counter()
    try:
        require_host(host)
        if not address or not password:
            raise ValueError("Enter your test email and password.")
        with imaplib.IMAP4_SSL(host, IMAP, ssl_context=TLS, timeout=8) as inbox:
            inbox.login(address, password)
            result, data = inbox.select("INBOX")
            if result != "OK":
                raise ValueError("Cannot open INBOX.")

            count = int(data[0])
            if count == previous:  # No new mail since the last automatic check.
                return "", count, ""
            if count > 0:
                text = fetch_message(inbox, count)
    except (OSError, imaplib.IMAP4.error, ValueError, TypeError, LookupError,
            email.errors.MessageError) as error:
        if error.args and isinstance(error.args[0], bytes):
            error = error.args[0].decode(errors="replace")
        return finish("Email Receiving Failed", start, error), None, ""

    if count == 0:
        return finish("Inbox Empty", start), 0, ""
    return finish("Email Received Successfully", start), count, text

def fetch_record(inbox, number):
    result, data = inbox.fetch(str(number), "(RFC822)")
    if result != "OK" or not data or not isinstance(data[0], tuple):
        raise ValueError("The server did not return a message.")
    raw_message = data[0][1]
    message = email.message_from_bytes(raw_message, policy=policy.default)
    part = message.get_body(preferencelist=("plain", "html"))
    body = part.get_content().strip() if part else "(No text body)"
    return {"id": number, "from": str(message["From"] or ""), "subject": str(message["Subject"] or "(No subject)"), "body": body}

def fetch_message(inbox, number):
    message = fetch_record(inbox, number)
    return f"From: {message['from']}\nSubject: {message['subject']}\n\n{message['body']}"

def require_host(host):
    if host not in HOSTS:
        raise ValueError("Only the two local lab servers are permitted.")

def list_email(address, password, host=HOSTS[0]):
    """Fetch the newest 100 local messages through TLS-protected IMAP."""
    start = perf_counter()
    try:
        require_host(host)
        if not address or not password:
            raise ValueError("Enter your test email and password.")
        with imaplib.IMAP4_SSL(host, IMAP, ssl_context=TLS, timeout=8) as inbox:
            inbox.login(address, password)
            result, data = inbox.select("INBOX")
            if result != "OK":
                raise ValueError("Cannot open INBOX.")
            count = int(data[0])
            records = [fetch_record(inbox, i) for i in range(count, max(0, count-100), -1)]
    except (OSError, imaplib.IMAP4.error, ValueError, TypeError, LookupError, email.errors.MessageError) as error:
        if error.args and isinstance(error.args[0], bytes):
            error = error.args[0].decode(errors="replace")
        return finish("Email Receiving Failed", start, error), None, []
    return finish("Email Received Successfully" if count else "Inbox Empty", start), count, records

def finish(status, start, error=None):
    # The time for the TCP notification is measured separately.
    elapsed = perf_counter() - start
    result = f"{status} ({elapsed:.6f} s)"
    if error:
        result += f" - {error}"
    print(result)
    warning = notify(status)
    return result + warning
