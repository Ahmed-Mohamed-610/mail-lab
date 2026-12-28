"""Run 'python test_mail.py --demo' for a clean four-connection capture."""
import sys
import time

from client import HOSTS, receive_email, send_email
from lab import PASSWORD, USERS, start_lab

ali, sara, omar = USERS
a, b = HOSTS


def check(label, passed):
    if not passed:
        raise AssertionError(label)
    print(f"PASS | {label}", flush=True)


def demo():
    status = send_email(ali, PASSWORD, sara, "Lab meeting", "Meet at 10 AM in Lab 2.")
    check("SMTP delivery on A", status.startswith("Email Sent Successfully"))
    status, count, text = receive_email(sara, PASSWORD)
    check("IMAP subject and body", count == 1 and "Subject: Lab meeting" in text
          and "Meet at 10 AM in Lab 2." in text)


def other_cases():
    status, count, _ = receive_email(omar, PASSWORD)
    check("Empty inbox", count == 0 and status.startswith("Inbox Empty"))
    send_email(omar, PASSWORD, sara, "Updated time", "Meet at 11 instead.")
    _, count, text = receive_email(sara, PASSWORD)
    check("Newest of two messages", count == 2 and "Updated time" in text
          and "Meet at 11 instead." in text and "10 AM" not in text)
    check("Unchanged poll", receive_email(sara, PASSWORD, a, count) == ("", 2, ""))
    send_email(sara, PASSWORD, omar, "موعد المعمل", "المعاد الساعة عشرة", b)
    _, number, text = receive_email(omar, PASSWORD, b, 0)
    check("UTF-8 on server B", number == 1 and "موعد المعمل" in text
          and "المعاد الساعة عشرة" in text)
    check("Servers have separate inboxes", receive_email(omar, PASSWORD, a)[1] == 0)
    check("Wrong SMTP password", "Check email" in send_email(ali, "bad", sara, "Hi", "A"))
    check("Wrong IMAP password", receive_email(sara, "bad")[1] is None)
    result = send_email(ali, PASSWORD, "nobody@lab.test", "Test", "Hello")
    check("Unknown recipient", "Unknown test recipient" in result)
    check("Missing body", "five fields" in send_email(ali, PASSWORD, sara, "Hi", ""))
    check("Recovery after errors", receive_email(sara, PASSWORD)[1] == 2)


if __name__ == "__main__":
    start_lab()
    demo()
    if "--demo" not in sys.argv:
        other_cases()
    time.sleep(0.1)  # Let the listener print its final line.
    print("All checks passed.")
