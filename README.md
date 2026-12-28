# Mail Lab — Portfolio Edition

[![Automated verification](https://github.com/Ahmed-Mohamed-610/mail-lab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Ahmed-Mohamed-610/mail-lab/actions/workflows/ci.yml)

A local SMTP/IMAP/TCP protocol studio based on the team's Computer Networks 00207N email client project. This is a separate portfolio revision; the original submission and evidence are unchanged.

**Attribution:** This is based on a collaborative university Computer Networks team project. This repository contains a separate tested portfolio revision, with development and testing for demonstration. It does not claim solo authorship or disclose the other students’ identities.

## Actual local run

![Mail Lab in a real browser run with fictional test messages](test-results/actual-browser-run.jpg)

## Start on Windows

1. Install Python 3.10 or later. The first run may require an Internet connection just to install the `cryptography` dependency.
2. Extract this entire ZIP into one folder.
3. Double-click `Start.bat`. A local browser opens with three demo messages in Sara's inbox.
4. Select any message to read the full subject and body. Use Ali as the sending account, Sara as recipient, write a subject and body, and send. Then switch to Sara and refresh. Try server B to observe independent inboxes.
5. Close the command window or press Ctrl+C to stop the servers.

Manual launch (PowerShell):
    python -m pip install -r requirements.txt
    $env:LAB_HIGH_PORTS = "1"
    python web_app.py --demo

Linux/macOS:
    python -m pip install -r requirements.txt
    LAB_HIGH_PORTS=1 python web_app.py --demo

Open http://127.0.0.1:8765/ if the browser does not open automatically. Use `--port 8766` only if the browser UI's 8765 port is occupied. On macOS or other systems, the second loopback address must be available; see limitations below.

Remove `--demo` to start with empty inboxes.

## What changed

- Real local application: polished responsive HTML/CSS/JavaScript interface backed by Python.
- A complete inbox with newest-first subjects and separate sender/body reader, not just the latest email. Compose, account and server controls, visible message count and session status/latency.
- Retains actual SMTP and IMAP over verified TLS to two temporary loopback servers; TCP status listener on port 9999.
- The original `run.py` Tkinter window and latest-message function remain available for studying the earlier implementation.
- Ephemeral lab certificate authority and server certificate are created at startup. Certificate files are deleted once loaded into the TLS contexts. No private keys are packaged.
- The HTTP interface is bound to loopback and checks the local host/origin plus a per-session request token. No external email addresses or hosts are allowed; message rendering uses text, not HTML injection. Store only fictional data: in-memory inboxes are cleared on exit.
- The web activity log records request status in the browser; the TCP listener independently prints status in the terminal.

## Reproduce the tests

Close the running app first.
    LAB_HIGH_PORTS=1 python test_mail.py
    LAB_HIGH_PORTS=1 python test_web.py

In PowerShell set `$env:LAB_HIGH_PORTS = "1"` first, then run each Python command. High ports are 1465/1993; the original default ports 465/993 are retained when the environment variable is not set.

### Verification evidence

- Linux/Python 3.12: 12 original regression checks pass, including delivery, latest mail, UTF-8, server separation, wrong credentials, and recovery.
- Linux/Python 3.12: 16 additional integration checks pass, exercising actual HTTP entry page, asset serving, real demo messages, order/content, composer delivery, inbox refresh, isolated account/server, invalid credentials/recipient, host/origin and request token checks.
- Chromium browser manual automation test: the populated UI loaded with three actual local messages; selecting an older subject displayed that message; Ali sent a new fictional message via the composer; Sara refreshed and saw four messages; the new body and an older message displayed correctly.
- JavaScript passes `node --check app.js`.
- Windows launcher, macOS loopback configuration, legacy Tkinter GUI and system notifications were not directly tested on this environment. The previous coursework's supplied capture belongs to the original version, not this rerun.

### Limits

This is deliberately a small controlled educational lab, not a production mail server, hosted service or Internet mail client. It uses a fixed fictional test password and restricted SMTP/IMAP command subset; messages are not persisted and browser-local HTTP is not encrypted (mail transport itself uses TLS). Do not expose it to a public network or enter real credentials. To show the portfolio, use the actual test evidence and run it locally.

## Project map

`web_app.py` — HTTP interface and demo startup  
`index.html`, `style.css`, `app.js` — responsive UI  
`client.py` — SMTP sending, IMAP latest/list fetch, TLS client, timings/status  
`lab.py` — two temporary SMTP/IMAP services  
`tls_lab.py` — ephemeral local certificate configuration  
`notification_server.py` — local TCP status  
`test_mail.py`, `test_web.py` — regression/integration scripts  
`run.py` — original Tk desktop interface retained for compatibility  
`test-results/` — logs from actual tests and browser QA

### Local request validation
The HTTP interface bounds incomplete requests with a five-second socket timeout, accepts JSON content-type parameters, rejects non-object payloads, and returns safe validation messages without exposing exception details. Additional integration checks cover malformed requests.

### Current demo captures
Actual local Chromium renderings, 2026-12-28, using only fictional/synthetic data. All non-loopback requests were blocked during testing.

![Desktop demonstration](docs/current-demo-desktop.jpg)

[Mobile demonstration](docs/current-demo-mobile.jpg)
