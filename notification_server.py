import socket
from datetime import datetime
from time import perf_counter

ADDRESS = ("127.0.0.1", 9999)

def notify(status):
    start = perf_counter()
    try:
        with socket.create_connection(ADDRESS, timeout=2) as connection:
            line = status + "\n"
            connection.sendall(line.encode())
            connection.shutdown(socket.SHUT_WR)
            connection.recv(1)  # The server closes after printing the line.
        elapsed = perf_counter() - start
        print(f"Notification TCP: {elapsed:.6f} s")
        return ""
    except OSError as error:
        print("Notification unavailable:", error)
        return " | Notification unavailable"

def listen(server):
    print("Notification server listening on 127.0.0.1:9999", flush=True)
    with server:
        while True:
            connection, _ = server.accept()
            try:
                with connection, connection.makefile("rb") as stream:
                    connection.settimeout(3)
                    line = stream.readline(256)
                    text = line.decode(errors="replace").strip()
                    if text:
                        print(f"[{datetime.now():%H:%M:%S}] {text}", flush=True)
            except OSError as error:
                print("Notification read failed:", error)

if __name__ == "__main__":
    try:
        listen(socket.create_server(ADDRESS))
    except (KeyboardInterrupt, OSError) as error:
        print("Server stopped.", error)
