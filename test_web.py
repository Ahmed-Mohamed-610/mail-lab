"""Integration tests through the actual HTTP entry point and TLS servers."""
from http.client import HTTPConnection
import json
from threading import Thread
from web_app import start_web, TOKEN
from client import HOSTS, send_email

def check(label, condition):
    assert condition, label
    print("PASS |", label, flush=True)


def call(method, path, body=None, token=TOKEN, extra=None):
    c = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
    headers = {"Content-Type": "application/json", "X-Lab-Token": token}
    headers.update(extra or {})
    c.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
    response = c.getresponse()
    status, payload = response.status, response.read()
    c.close()
    return status, payload


def request(path, **kwargs):
    values = dict(server=0, account="sara@lab.test", password="demo123")
    values.update(kwargs)
    code, data = call("POST", "/api/" + path, values)
    return code, json.loads(data)


if __name__ == "__main__":
    server = start_web(0, demo=True)
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        code, response = call("GET", "/")
        check("Actual app entry page served", code == 200 and b"Local mail. Real protocols." in response)
        check("JavaScript bundle served", call("GET", "/app.js")[0] == 200)
        check("Stylesheet served", call("GET", "/style.css")[0] == 200)
        code, cfg = call("GET", "/api/config")
        check("Local configuration", code == 200 and len(json.loads(cfg)["accounts"]) == 3)
        _, data = request("inbox")
        check("Demo messages received via real TLS transport", data["ok"] and data["count"] == 3)
        check("Newest-first inbox and selected-message detail", data["messages"][0]["subject"] == "Delivery test completed" and "weekly" in data["messages"][-1]["subject"].lower())
        _, data = request("send", account="ali@lab.test", recipient="sara@lab.test", subject="Another test", body="Real HTTP-to-SMTP payload.")
        check("Submit composer through HTTP/SMTP", data["ok"])
        _, data = request("inbox")
        check("Refresh retrieves sent text through IMAP", data["count"] == 4 and data["messages"][0]["body"] == "Real HTTP-to-SMTP payload.")
        _, data = request("inbox", server=1)
        check("Separate server inbox", data["ok"] and data["count"] == 0)
        _, data = request("inbox", account="omar@lab.test")
        check("Separate account inbox", data["ok"] and data["count"] == 0)
        _, data = request("inbox", password="bad")
        check("Wrong credentials denied", not data["ok"] and data["count"] is None)
        check("Invalid recipient rejected", request("send", recipient="external@example.invalid", subject="test", body="hello")[0] == 400)
        check("Unexpected host rejected", call("GET", "/", extra={"Host": "not-local.invalid"})[0] == 403)
        check("Missing anti-CSRF token rejected", call("POST", "/api/inbox", {}, token="bad")[0] == 403)
        check("Cross-origin request rejected", call("POST", "/api/inbox", {}, extra={"Origin": "https://example.invalid"})[0] == 403)
        check("Non-loopback mail host rejected", "Only the two local" in send_email("ali@lab.test", "demo123", "sara@lab.test", "Test", "Body", host="example.invalid"))
        check("JSON arrays rejected", call("POST", "/api/inbox", [1,2])[0] == 400)
        check("Missing fields produce a safe error", json.loads(call("POST", "/api/inbox", {})[1])["error"] == "Missing required field")
        check("JSON charset accepted", call("POST", "/api/inbox", dict(server=0,account="sara@lab.test",password="demo123"), extra={"Content-Type":"application/json; charset=utf-8"})[0] == 200)
        print("All 19 web checks passed.")
    finally:
        server.shutdown()
        server.server_close()
