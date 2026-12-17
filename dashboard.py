"""Local browser dashboard for RoadScan."""
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import threading
import webbrowser

from roadscan import Demo, Vehicle

PAGE = Path(__file__).with_name("dashboard.html")
TOKEN = secrets.token_urlsafe(32)


class Dashboard:
    def __init__(self):
        self.vehicle = None
        self.lock = threading.Lock()
        self.stopping = False

    def close(self):
        if self.vehicle is not None:
            vehicle, self.vehicle = self.vehicle, None
            vehicle.close()

    def request(self, action, data):
        with self.lock:
            if self.stopping:
                raise ValueError("Dashboard is stopping.")
            if action == "/quit":
                self.stopping = True
            return self.dispatch(action, data)

    def dispatch(self, action, data):
        if action == "/connect":
            self.close()
            port = data.get("port", "").strip()
            if not data.get("demo") and not port:
                raise ValueError("Enter your adapter’s serial port.")
            self.vehicle = Demo() if data.get("demo") else Vehicle(port)
        elif action in {"/disconnect", "/quit"}:
            self.close()
        elif action in {"/sample", "/codes", "/issue-scan"}:
            if self.vehicle is None:
                raise ValueError("Connect a vehicle or start the demo first.")
            if action == "/issue-scan":
                return {
                    "source": "Simulated vehicle (demo)" if isinstance(self.vehicle, Demo)
                    else "Vehicle via generic OBD-II",
                    "codes": self.vehicle.codes(),
                }
            if action == "/codes":
                return self.vehicle.codes()
            return self.vehicle.sample(data.get("elapsed", 0))
        else:
            raise ValueError("Unknown action.")
        return {}


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body, kind="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def trusted_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.trusted_host() or self.path != "/":
            self.send_error(404)
            return
        self.respond(200, PAGE.read_text(encoding="utf-8").replace("__TOKEN__", TOKEN).encode(), "text/html")

    def do_POST(self):
        if not self.trusted_host() or not hmac.compare_digest(
            self.headers.get("X-RoadScan-Token", "").encode(), TOKEN.encode()
        ):
            self.send_error(403)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                raise ValueError("Invalid request size.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Expected a JSON object.")
            result = self.server.dashboard.request(self.path, data)
        except (ValueError, OSError, RuntimeError) as exc:
            self.respond(400, json.dumps({"error": str(exc)}).encode())
            return
        self.respond(200, json.dumps(result).encode())
        if self.path == "/quit":
            threading.Thread(target=self.server.shutdown, daemon=True).start()

    def log_message(self, *args):
        pass


def main():
    dashboard = Dashboard()
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.dashboard = dashboard
        url = f"http://127.0.0.1:{server.server_port}/"
        print(url, flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        finally:
            with dashboard.lock:
                dashboard.close()


if __name__ == "__main__":
    main()
