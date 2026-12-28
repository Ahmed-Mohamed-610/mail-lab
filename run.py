import tkinter as tk
from tkinter import ttk, messagebox
from concurrent.futures import ThreadPoolExecutor
from client import HOSTS, send_email, receive_email
from lab import USERS, PASSWORD, start_lab

NAVY, TEAL, PAPER = "#17324c", "#08796f", "#edf3f6"

def show(text=""):
    inbox.config(state="normal")
    inbox.delete("1.0", "end")
    inbox.insert("1.0", text)
    inbox.config(state="disabled")

def credentials():
    host = HOSTS[server.current()]
    return host, account.get().strip(), password.get()

def account_changed(*args):
    show()
    status.set("Fetch the latest email for this account.")

def submit(action):
    if send["state"] == "disabled":
        return
    host, user, secret = credentials()
    if action == "send":
        status.set("Sending...")
        to = recipient.get().strip()
        title = subject.get()
        text = body.get("1.0", "end-1c")
        job = pool.submit(send_email, user, secret, to, title, text, host)
    else:
        previous = None
        if action == "poll":
            previous = seen.get((host, user), 0)
        else:
            status.set("Opening inbox...")
        job = pool.submit(receive_email, user, secret, host, previous)
    send["state"] = fetch["state"] = "disabled"
    root.after(50, complete, job, action, (host, user, secret))

def complete(job, action, login):
    # Only the Tkinter thread updates the window.
    if not job.done():
        return root.after(50, complete, job, action, login)
    send["state"] = fetch["state"] = "normal"
    if job.exception():
        return status.set(f"Request failed: {job.exception()}")
    if login != credentials():  # The user switched accounts while waiting.
        return
    if action == "send":
        return status.set(job.result())
    result, count, text = job.result()
    if not result:
        return
    status.set(result)
    show(text or result)
    if count is None:
        return alerts.set(False)
    host, user, _ = login
    seen[(host, user)] = count
    if action == "poll" and text and alerts.get():
        try:
            from plyer import notification
            notification.notify(title="New mail", message=text[:120], timeout=5)
        except Exception as error:
            print("Desktop alert unavailable:", error)
            root.bell()

def poll():
    if alerts.get():
        submit("poll")
    root.after(5000, poll)

def place(widget, row, column, span=1, sticky="ew"):
    widget.grid(row=row, column=column, columnspan=span, sticky=sticky, padx=7, pady=5)
    return widget

if __name__ == "__main__":
    root = tk.Tk()
    root.title("Mail Lab | Email client")
    root.configure(bg=PAPER, padx=14, pady=12)
    root.option_add("*Font", "{Segoe UI} 11")
    root.option_add("*Label.Foreground", NAVY)
    root.option_add("*Label.Background", PAPER)
    root.columnconfigure(tuple(range(6)), weight=1, uniform="fields")
    root.rowconfigure(6, weight=1)
    try:
        start_lab()
    except OSError as error:
        messagebox.showerror("Mail Lab", f"Cannot start local servers. Close other copies.\n{error}")
        raise SystemExit(1)

    pool = ThreadPoolExecutor(max_workers=1)
    seen = {}
    alerts = tk.BooleanVar()
    status = tk.StringVar(value="Ready. Use a test account on either server.")
    account = tk.StringVar(value=USERS[0])
    password = tk.StringVar(value=PASSWORD)
    recipient = tk.StringVar(value=USERS[1])

    heading = ("Segoe UI", 14, "bold")
    place(tk.Label(text="Mail Lab", font=("Segoe UI", 19, "bold")), 0, 0, sticky="w")
    place(tk.Label(text="Test server"), 0, 1, sticky="e")
    choices = (f"A  /  {HOSTS[0]}", f"B  /  {HOSTS[1]}")
    server = place(ttk.Combobox(values=choices, state="readonly"), 0, 2, 2)
    server.current(0)
    place(tk.Checkbutton(text="New mail alerts (5 s)", variable=alerts, bg=PAPER, fg=NAVY), 0, 4, 2, "e")

    for column, label in enumerate(["Your email", "Password", "Recipient"]):
        place(tk.Label(text=label), 1, 2 * column, 2, "w")
    place(ttk.Combobox(values=USERS, textvariable=account), 2, 0, 2)
    place(ttk.Entry(textvariable=password, show="*"), 2, 2, 2)
    place(ttk.Combobox(values=USERS, textvariable=recipient), 2, 4, 2)

    place(tk.Label(text="Compose", font=heading), 3, 0, 3, "w")
    place(tk.Label(text="Latest email", font=heading), 3, 3, 3, "w")
    place(tk.Label(text="Subject"), 4, 0, sticky="w")
    subject = place(ttk.Entry(), 4, 1, 2)
    place(tk.Label(text="Message"), 5, 0, sticky="w")
    editor = dict(width=36, height=8, wrap="word", relief="flat", padx=10, pady=10, fg=NAVY)
    body = place(tk.Text(undo=True, **editor), 6, 0, 3, "nsew")
    inbox = place(tk.Text(**editor), 4, 3, 3, "nsew")
    inbox.grid_configure(rowspan=3)
    show("Choose your account and fetch its latest email.")

    send = tk.Button(text="Send email", command=lambda: submit("send"), bg=TEAL, fg="white")
    fetch = tk.Button(text="Fetch latest", command=lambda: submit("fetch"), bg=NAVY, fg="white")
    place(send, 7, 0, 3)
    place(fetch, 7, 3, 3)
    place(tk.Label(textvariable=status, fg=TEAL, anchor="w", wraplength=740), 8, 0, 6)
    server.bind("<<ComboboxSelected>>", account_changed)
    for field in account, password:
        field.trace_add("write", account_changed)
    poll()
    root.mainloop()
