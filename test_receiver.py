#!/usr/bin/env python3
"""Tiny stand-in for the PC app, for testing the iPhone app.
Usage:  python test_receiver.py [folder]
Saves into ./received by default. Optional: `pip install zeroconf` so the iPhone finds it automatically;
without it, type this PC's IP address in the app.
"""
import json, os, socket, sys, urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

PORT = 8765
FOLDER = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "received")
NAME = socket.gethostname()
os.makedirs(FOLDER, exist_ok=True)

def unique_path(name):
    base, ext = os.path.splitext(name)
    path, n = os.path.join(FOLDER, name), 1
    while os.path.exists(path):
        path = os.path.join(FOLDER, f"{base} ({n}){ext}"); n += 1
    return path

class Handler(BaseHTTPRequestHandler):
    def reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        if self.path == "/ping": self.reply(200, {"name": NAME, "ver": 1})
        else: self.reply(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/upload": return self.reply(404, {"error": "not found"})
        name = os.path.basename(urllib.parse.unquote(self.headers.get("X-Filename", "upload.bin")).replace("\\", "/")) or "upload.bin"
        remaining = int(self.headers.get("Content-Length", 0))
        path = unique_path(name)
        with open(path, "wb") as f:
            while remaining > 0:
                chunk = self.rfile.read(min(1 << 20, remaining))
                if not chunk: break
                f.write(chunk); remaining -= len(chunk)
        if remaining: os.remove(path); return self.reply(400, {"error": "incomplete"})
        print("saved", path)
        self.reply(200, {"saved": os.path.basename(path)})

def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(("10.255.255.255", 1)); return s.getsockname()[0]
    except OSError: return "127.0.0.1"
    finally: s.close()

if __name__ == "__main__":
    ip = local_ip()
    zc = None
    try:
        from zeroconf import Zeroconf, ServiceInfo
        zc = Zeroconf()
        zc.register_service(ServiceInfo("_photodrop._tcp.local.", f"{NAME}._photodrop._tcp.local.",
                                        addresses=[socket.inet_aton(ip)], port=PORT, properties={"ver": "1"}))
        print("Advertising on Bonjour as", NAME)
    except ImportError:
        print("zeroconf not installed: type", ip, "in the iPhone app")
    print(f"Listening on {ip}:{PORT}, saving to {FOLDER}")
    try: ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
    finally:
        if zc: zc.unregister_all_services(); zc.close()
