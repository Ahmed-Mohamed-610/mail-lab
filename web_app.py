"""Loopback-only browser UI for the original TLS SMTP/IMAP lab."""
import argparse
import json
import os
from pathlib import Path
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import socket
from urllib.parse import urlsplit
import webbrowser

from client import HOSTS, list_email, send_email, SMTP, IMAP
from lab import USERS, PASSWORD, start_lab

BASE = Path(__file__).parent
TOKEN = secrets.token_urlsafe(32)
FILES = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8"), "/style.css": ("style.css", "text/css; charset=utf-8")}


class Handler(BaseHTTPRequestHandler):
    timeout = 5  # bound incomplete local requests; demo is never public-facing

    def log_message(self, *_):
        pass

    def reply(self, code, data, content_type="application/json; charset=utf-8"):
        body = json.dumps(data, ensure_ascii=False).encode() if not isinstance(data, bytes) else data
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", len(body))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; form-action 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def local_hosts(self):
        # The managed local development preview forwards a second loopback port.
        ports = {self.server.server_port}
        if os.getenv("LAB_LOCAL_PREVIEW") == "1":
            ports.add(4173)
        return {f"{host}:{port}" for host in ("127.0.0.1", "localhost") for port in ports}

    def trusted_host(self):
        return self.headers.get("Host") in self.local_hosts()

    def do_GET(self):
        if not self.trusted_host():
            return self.reply(403, {"error": "Local origin required"})
        path = urlsplit(self.path).path
        if path == "/api/config":
            return self.reply(200, {"accounts": USERS, "token": TOKEN, "smtp": SMTP, "imap": IMAP})
        if path in FILES:
            file, content_type = FILES[path]
            return self.reply(200, (BASE / file).read_bytes(), content_type)
        self.reply(404, {"error": "Not found"})

    def do_POST(self):
        if not self.trusted_host() or self.headers.get("X-Lab-Token") != TOKEN:
            return self.reply(403, {"error": "Local session required"})
        origin = self.headers.get("Origin")
        if origin and origin not in {"http://" + host for host in self.local_hosts()}:
            return self.reply(403, {"error": "Local origin required"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 50_000 or self.headers.get_content_type() != "application/json":
                raise ValueError("Invalid request")
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError("Incomplete request")
            d = json.loads(raw)
            if not isinstance(d, dict):
                raise ValueError("Expected a JSON object")
            server = d["server"]
            if type(server) is not int or server not in (0, 1) or d["account"] not in USERS:
                raise ValueError("Choose a lab account and server")
            secret = d["password"]
            if not isinstance(secret, str) or len(secret) > 100:
                raise ValueError("Invalid lab password")
            host, account = HOSTS[server], d["account"]
            if self.path == "/api/inbox":
                status, count, messages = list_email(account, secret, host)
                return self.reply(200, {"ok": count is not None, "status": status, "count": count, "messages": messages})
            if self.path == "/api/send":
                if d["recipient"] not in USERS:
                    raise ValueError("Choose a local lab recipient")
                if not all(isinstance(d.get(k), str) for k in ("subject", "body")):
                    raise ValueError("Invalid message")
                status = send_email(account, secret, d["recipient"], d["subject"], d["body"], host)
                return self.reply(200, {"ok": status.startswith("Email Sent Successfully"), "status": status})
            return self.reply(404, {"error": "Not found"})
        except socket.timeout:
            return self.reply(408, {"error": "Request timed out"})
        except KeyError:
            return self.reply(400, {"error": "Missing required field"})
        except (ValueError, TypeError):
            return self.reply(400, {"error": "Invalid request data"})


def start_web(port=8765, demo=False):
    start_lab()
    if demo:
        # The sample messages are actually sent through the lab SMTP server.
        send_email(USERS[0], PASSWORD, USERS[1], "Weekly lab review", "Hi Sara,\n\nThe SMTP and IMAP tests are ready for review. Please check both server inboxes.\n\nAli")
        send_email(USERS[2], PASSWORD, USERS[1], "Updated meeting agenda", "Hi Sara,\n\nFor our next session, please bring the network capture and protocol notes.\n\nOmar")
        send_email(USERS[0], PASSWORD, USERS[1], "Delivery test completed", "Hi Sara,\n\nThis message was delivered through our local SMTP server and retrieved through IMAP over TLS.\n\nNext step: verify the selected message and compare the notification timestamp.\n\nThanks,\nAli")
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", choices=["127.0.0.1", "localhost"], default="127.0.0.1")
    parser.add_argument("--strictPort", action="store_true")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    server = start_web(args.port, args.demo)
    url = f"http://127.0.0.1:{server.server_port}/"
    print("Mail Lab local interface:", url, flush=True)
    if not args.no_browser:
        threading.Timer(.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
