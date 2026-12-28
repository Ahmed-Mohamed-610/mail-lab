"""Two temporary mail servers for the three lab accounts."""
import base64, shlex
import socket, socketserver, ssl
from threading import Thread, Lock
from tls_lab import localhost_context
import client
import notification_server

USERS = ("ali@lab.test", "sara@lab.test", "omar@lab.test")
PASSWORD = "demo123"

class MailHandler(socketserver.StreamRequestHandler):
    timeout = 10

    def reply(self, *lines):
        for line in lines:
            self.wfile.write((line + "\r\n").encode())

    def read(self):
        line = self.rfile.readline(65537)
        if not line or len(line) > 65536:
            raise ConnectionError("Closed connection or oversized command")
        return line.rstrip(b"\r\n")

    def handle(self):
        try:
            if self.server.server_address[1] == client.SMTP:
                self.smtp()
            else:
                self.imap()
        except (OSError, ValueError, IndexError) as error:
            print("Mail session ended:", error)

    def ask(self, prompt):
        question = base64.b64encode(prompt.encode()).decode()
        self.reply("334 " + question)
        return base64.b64decode(self.read()).decode()

    def read_message(self):
        # SMTP uses a line containing just a dot to end the message.
        lines, size = [], 0
        while True:
            line = self.read()
            if line == b".":
                break
            if line.startswith(b".."):
                line = line[1:]
            size += len(line) + 2
            if size > 256_000:
                raise ValueError("Message too large")
            lines.append(line)
        return b"\r\n".join(lines) + b"\r\n"

    def smtp(self):
        self.reply("220 lab.test ESMTP ready")
        user = sender = recipient = None
        while True:
            command, _, address = self.read().decode().partition(":")
            command = command.upper()
            address = address.strip(" <>")
            if command.startswith("EHLO "):
                self.reply("250-lab.test", "250 AUTH LOGIN")
            elif command == "AUTH LOGIN" and user is None:
                user = self.ask("Username:")
                password = self.ask("Password:")
                if user not in USERS or password != PASSWORD:
                    return self.reply("535 Invalid login")
                self.reply("235 Login accepted")
            elif command == "MAIL FROM" and user:
                sender = address if address == user else None
                recipient = None
                self.reply("250 OK" if sender else "550 Wrong sender")
            elif command == "RCPT TO" and sender:
                recipient = address if address in USERS else None
                self.reply("250 OK" if recipient else "550 Unknown recipient")
            elif command == "DATA" and recipient:
                self.reply("354 End with a dot on its own line")
                message = self.read_message()
                with self.server.box_lock:
                    full = len(self.server.boxes[recipient]) >= 100
                    if not full:
                        self.server.boxes[recipient].append(message)
                self.reply("452 Mailbox full" if full else "250 Stored")
                sender = recipient = None
            elif command == "RSET":
                sender = recipient = None
                self.reply("250 Reset")
            elif command == "QUIT":
                return self.reply("221 Bye")
            else:
                self.reply("503 Bad command sequence")

    def imap(self):
        self.reply("* OK IMAP4rev1 ready")
        user = box = None
        while True:
            tag, command, *args = shlex.split(self.read().decode())
            command = command.upper()
            if command == "CAPABILITY":
                self.reply("* CAPABILITY IMAP4rev1")
            elif command == "LOGIN" and len(args) == 2 and args[0] in USERS and args[1] == PASSWORD and user is None:
                user = args[0]
            elif command == "SELECT" and user and args == ["INBOX"]:
                with self.server.box_lock:
                    box = list(self.server.boxes[user])
                self.reply(f"* {len(box)} EXISTS", "* 0 RECENT")
            elif command == "FETCH" and box is not None and len(args) == 2 and args[1].upper() == "(RFC822)" and args[0].isdigit() and 1 <= int(args[0]) <= len(box):
                number = int(args[0])
                raw = box[number - 1]  # IMAP starts at 1, Python lists start at 0.
                size = "{" + str(len(raw)) + "}"
                self.reply(f"* {number} FETCH (RFC822 {size}")
                self.wfile.write(raw + b")\r\n")
            elif command == "LOGOUT":
                return self.reply("* BYE Closing", f"{tag} OK LOGOUT")
            else:
                reason = "Invalid email or password" if command == "LOGIN" else "Request denied"
                self.reply(f"{tag} NO {reason}")
                continue
            self.reply(f"{tag} OK {command} complete")

class MailServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

def start_lab():
    tls = localhost_context(client.HOSTS, client.TLS)
    for host in client.HOSTS:
        # SMTP and IMAP share inboxes on this host only.
        boxes = {user: [] for user in USERS}
        box_lock = Lock()
        for port in (client.SMTP, client.IMAP):
            server = MailServer((host, port), MailHandler)
            server.boxes = boxes
            server.box_lock = box_lock
            server.socket = tls.wrap_socket(server.socket, server_side=True,
                                            do_handshake_on_connect=False)
            Thread(target=server.serve_forever, daemon=True).start()
        print(f"Test mail server {host} | SMTP {client.SMTP} | IMAP {client.IMAP}")
    listener = socket.create_server(notification_server.ADDRESS)
    Thread(target=notification_server.listen, args=(listener,), daemon=True).start()
