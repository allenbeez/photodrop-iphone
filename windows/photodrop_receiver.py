"""PhotoDrop Receiver for Windows.

Receives photos and videos sent from the PhotoDrop iPhone app over the local WiFi
and saves them into a folder (default: Pictures\\PhotoDrop).
Follows PROTOCOL.md (version 1) in the repository root.

Run with --headless [folder] to run without a window (used for testing).
"""
import json
import os
import queue
import socket
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP_NAME = "PhotoDrop Receiver"
PORT = 8765
SERVICE_TYPE = "_photodrop._tcp.local."
CHUNK = 1 << 20  # 1 MB


# ---------------------------------------------------------------- settings

def settings_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "PhotoDrop", "settings.json")


def default_folder():
    return os.path.join(os.path.expanduser("~"), "Pictures", "PhotoDrop")


def load_settings():
    s = {"folder": default_folder()}
    try:
        with open(settings_path(), encoding="utf-8") as f:
            s.update(json.load(f))
    except (OSError, ValueError):
        pass
    return s


def save_settings(s):
    path = settings_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=2)


# ---------------------------------------------------------------- receiver

def safe_name(raw):
    """Decode the X-Filename header and keep only the base name."""
    name = urllib.parse.unquote(raw or "")
    name = name.replace("\\", "/").split("/")[-1]
    # Characters Windows does not allow in file names.
    name = "".join("_" if c in '<>:"|?*' or ord(c) < 32 else c for c in name)
    name = name.strip(" .")
    return name or "upload.bin"


def unique_path(folder, name):
    base, ext = os.path.splitext(name)
    path, n = os.path.join(folder, name), 1
    while os.path.exists(path):
        path = os.path.join(folder, f"{base} ({n}){ext}")
        n += 1
    return path


class Receiver:
    """HTTP server + Bonjour advertisement. Events go to self.events (a Queue)."""

    def __init__(self, folder, name=None, port=PORT):
        self.folder = folder
        self.name = name or socket.gethostname()
        self.port = port
        self.events = queue.Queue()
        self._lock = threading.Lock()  # guards picking a unique file name
        self._server = None
        self._zc = None

    def set_folder(self, folder):
        self.folder = folder

    def start(self):
        receiver = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def reply(self, code, obj):
                body = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path.split("?")[0] == "/ping":
                    self.reply(200, {"name": receiver.name, "ver": 1})
                else:
                    self.reply(404, {"error": "not found"})

            def do_POST(self):
                if self.path.split("?")[0] != "/upload":
                    self.close_connection = True
                    return self.reply(404, {"error": "not found"})
                receiver.handle_upload(self)

        self._server = ThreadingHTTPServer(("0.0.0.0", self.port), Handler)
        self._server.daemon_threads = True
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        self._advertise()

    def handle_upload(self, h):
        name = safe_name(h.headers.get("X-Filename"))
        try:
            remaining = int(h.headers.get("Content-Length", ""))
        except ValueError:
            h.close_connection = True
            return h.reply(411, {"error": "Content-Length required"})
        folder = self.folder
        try:
            os.makedirs(folder, exist_ok=True)
            with self._lock:
                path = unique_path(folder, name)
                f = open(path, "xb")  # create now so a parallel upload can't take the name
        except OSError as e:
            h.close_connection = True
            self.events.put(("error", f"Could not save {name}: {e}"))
            return h.reply(500, {"error": str(e)})
        self.events.put(("receiving", name))
        try:
            with f:
                while remaining > 0:
                    chunk = h.rfile.read(min(CHUNK, remaining))
                    if not chunk:
                        break
                    f.write(chunk)
                    remaining -= len(chunk)
        except OSError as e:
            remaining = remaining or 1
            self.events.put(("error", f"{name}: {e}"))
        if remaining:
            try:
                os.remove(path)
            except OSError:
                pass
            h.close_connection = True
            self.events.put(("error", f"{name} did not arrive completely"))
            return h.reply(400, {"error": "incomplete"})
        saved = os.path.basename(path)
        self.events.put(("saved", saved))
        h.reply(200, {"saved": saved})

    def _advertise(self):
        try:
            from zeroconf import IPVersion, ServiceInfo, Zeroconf
        except ImportError:
            self.events.put(("info", "Automatic discovery unavailable; type this PC's IP in the iPhone app."))
            return
        try:
            ips = [ip for ip in local_ips() if not ip.startswith("127.")]
            self._zc = Zeroconf(ip_version=IPVersion.V4Only)
            info = ServiceInfo(
                SERVICE_TYPE,
                f"{self.name}.{SERVICE_TYPE}",
                addresses=[socket.inet_aton(ip) for ip in ips],
                port=self.port,
                properties={"ver": "1"},
                server=f"{socket.gethostname()}-photodrop.local.",
            )
            self._zc.register_service(info, allow_name_change=True)
        except Exception as e:  # discovery is a convenience, never fatal
            self.events.put(("info", f"Automatic discovery failed ({e}); type this PC's IP in the iPhone app."))

    def stop(self):
        if self._zc:
            try:
                self._zc.unregister_all_services()
                self._zc.close()
            except Exception:
                pass
        if self._server:
            self._server.shutdown()
            self._server.server_close()


def local_ips():
    """IPv4 addresses of this PC, the main one (the one with internet route) first."""
    ips = []
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ips.append(s.getsockname()[0])
    except OSError:
        pass
    finally:
        s.close()
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    return ips or ["127.0.0.1"]


# ---------------------------------------------------------------- start with Windows

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def get_autostart():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, "PhotoDropReceiver")
            return True
    except (ImportError, OSError):
        return False


def set_autostart(on):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            if getattr(sys, "frozen", False):  # the .exe
                cmd = f'"{sys.executable}" --minimized'
            else:
                cmd = f'"{sys.executable}" "{os.path.abspath(__file__)}" --minimized'
            winreg.SetValueEx(k, "PhotoDropReceiver", 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(k, "PhotoDropReceiver")
            except OSError:
                pass


# ---------------------------------------------------------------- window

def run_gui(minimized=False):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    settings = load_settings()
    root = tk.Tk()
    root.title(APP_NAME)
    root.geometry("560x420")
    root.minsize(460, 340)

    receiver = Receiver(settings["folder"])
    try:
        receiver.start()
    except OSError as e:
        messagebox.showerror(APP_NAME, f"Could not start on port {PORT}.\n\n"
                             f"Is PhotoDrop Receiver already running? (Check the taskbar.)\n\n{e}")
        root.destroy()
        return

    pad = {"padx": 12, "pady": 4}
    tk.Label(root, text="Ready to receive from your iPhone", font=("Segoe UI", 14, "bold"),
             fg="#1a7f37").pack(anchor="w", padx=12, pady=(12, 2))
    tk.Label(root, text=f"In the PhotoDrop app, tap “{receiver.name}”.", font=("Segoe UI", 10)).pack(anchor="w", **pad)
    ips = ", ".join(i for i in local_ips() if not i.startswith("127.")) or "unknown"
    tk.Label(root, text=f"Not listed? Type this IP in the app: {ips}   port {PORT}",
             font=("Segoe UI", 10)).pack(anchor="w", **pad)

    row = tk.Frame(root)
    row.pack(fill="x", **pad)
    tk.Label(row, text="Saving to:", font=("Segoe UI", 10)).pack(side="left")
    folder_var = tk.StringVar(value=settings["folder"])
    tk.Label(row, textvariable=folder_var, font=("Segoe UI", 10, "bold"), anchor="w").pack(side="left", fill="x", expand=True, padx=6)

    btns = tk.Frame(root)
    btns.pack(fill="x", **pad)

    def open_folder():
        os.makedirs(folder_var.get(), exist_ok=True)
        os.startfile(folder_var.get())  # Windows only

    def change_folder():
        chosen = filedialog.askdirectory(initialdir=folder_var.get(), title="Where should photos be saved?")
        if chosen:
            chosen = os.path.normpath(chosen)
            folder_var.set(chosen)
            receiver.set_folder(chosen)
            settings["folder"] = chosen
            save_settings(settings)

    ttk.Button(btns, text="Open folder", command=open_folder).pack(side="left")
    ttk.Button(btns, text="Change folder…", command=change_folder).pack(side="left", padx=6)

    auto_var = tk.BooleanVar(value=get_autostart())

    def toggle_auto():
        try:
            set_autostart(auto_var.get())
        except Exception as e:
            auto_var.set(not auto_var.get())
            messagebox.showerror(APP_NAME, f"Could not change the startup setting.\n\n{e}")

    ttk.Checkbutton(btns, text="Start with Windows", variable=auto_var, command=toggle_auto).pack(side="right")

    tk.Label(root, text="Received:", font=("Segoe UI", 10)).pack(anchor="w", padx=12, pady=(8, 0))
    logbox = tk.Listbox(root, font=("Segoe UI", 10))
    logbox.pack(fill="both", expand=True, padx=12, pady=(2, 6))
    status_var = tk.StringVar(value="Waiting…")
    tk.Label(root, textvariable=status_var, font=("Segoe UI", 9), fg="#555", anchor="w").pack(fill="x", padx=12, pady=(0, 10))

    count = [0]

    def poll():
        try:
            while True:
                kind, text = receiver.events.get_nowait()
                if kind == "receiving":
                    status_var.set(f"Receiving {text}…")
                elif kind == "saved":
                    count[0] += 1
                    logbox.insert(0, f"✓  {text}")
                    status_var.set(f"{count[0]} file(s) received this session")
                elif kind == "error":
                    logbox.insert(0, f"✗  {text}")
                    status_var.set("Last file failed, see the list above")
                else:
                    status_var.set(text)
        except queue.Empty:
            pass
        root.after(300, poll)

    def on_close():
        receiver.stop()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    if minimized:
        root.iconify()
    poll()
    root.mainloop()


def run_headless(folder):
    r = Receiver(os.path.abspath(folder))
    r.start()
    print(f"{APP_NAME}: listening on port {PORT}, saving to {r.folder}", flush=True)
    try:
        while True:
            kind, text = r.events.get()
            print(kind, text, flush=True)
    except KeyboardInterrupt:
        r.stop()


if __name__ == "__main__":
    if sys.stdout is None:  # the windowed .exe has no console
        sys.stdout = sys.stderr = open(os.devnull, "w")
    args = sys.argv[1:]
    if args and args[0] == "--headless":
        run_headless(args[1] if len(args) > 1 else "received")
    else:
        run_gui(minimized="--minimized" in args)
