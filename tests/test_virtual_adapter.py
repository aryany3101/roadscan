"""Exercise the CLI and python-OBD over a Unix pseudo-terminal."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request

from virtual_elm327 import REPLIES, virtual_adapter

CLI = Path(__file__).resolve().parents[1] / "roadscan.py"


@unittest.skipUnless(os.name == "posix", "A Unix pseudo-terminal is required")
class VirtualAdapterTest(unittest.TestCase):
    def run_adapter(self, *args, overrides=None, dashboard_test=None):
        with virtual_adapter(overrides) as (port, requests):
            if dashboard_test is None:
                result = subprocess.run(
                    [sys.executable, str(CLI), "--port", port, *args],
                    capture_output=True, text=True, timeout=30,
                )
            else:
                result = dashboard_test(port)
        self.assertTrue(all(command in REPLIES or command in {"\x7f\x7f", "0600", "0900"}
                            for command in requests), requests)
        return result, requests

    def test_stored_code_and_empty_pending(self):
        result, requests = self.run_adapter("scan")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("P0141", result.stdout)
        self.assertIn("## Pending codes\n\nThe ECU returned no codes", result.stdout)
        self.assertIn("07", requests)

    def test_pending_code_and_no_stored_response(self):
        result, _ = self.run_adapter(
            "scan", overrides={"03": "NO DATA", "07": "7E8 04 47 01 03 00"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("## Stored codes\n\nNo usable response", result.stdout)
        self.assertIn("## Pending codes\n\n- P0300", result.stdout)

    def test_live_values_and_missing_reply(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "live.csv"
            result, _ = self.run_adapter(
                "log", "--csv", str(path), "--duration", "0.2",
                "--interval", "0.05", overrides={"0115": "NO DATA"},
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            with path.open(newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertTrue(rows)
            for row in rows:
                self.assertEqual(row["source"], "vehicle")
                self.assertEqual(float(row["rpm"]), 2000)
                self.assertEqual(float(row["speed_kmh"]), 70)
                self.assertEqual(float(row["coolant_c"]), 88)
                self.assertEqual(float(row["throttle_pct"]), 20)
                self.assertEqual(row["o2_b1s2_v"], "")

    def test_dashboard_connect_live_codes_and_quit(self):
        def check_dashboard(port):
            from dashboard import Dashboard, Handler, ThreadingHTTPServer, TOKEN

            with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
                server.dashboard = Dashboard()
                address = f"http://127.0.0.1:{server.server_port}"
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()

                def post(path, data=None):
                    request = urllib.request.Request(
                        address + path, json.dumps(data or {}).encode(),
                        {"X-RoadScan-Token": TOKEN},
                    )
                    with urllib.request.urlopen(request, timeout=15) as response:
                        return json.load(response)

                try:
                    with urllib.request.urlopen(address, timeout=5) as response:
                        page = response.read().decode()
                    self.assertIn("Live readings", page)
                    self.assertIn(TOKEN, page)
                    post("/connect", {"port": port})
                    self.assertEqual(post("/sample")["rpm"], 2000)
                    codes = post("/codes")
                    self.assertEqual(codes["Stored"][0][0], "P0141")
                    self.assertEqual(codes["Pending"], [])
                    issue_scan = post("/issue-scan")
                    self.assertEqual(issue_scan["source"], "Vehicle via generic OBD-II")
                    self.assertEqual(issue_scan["codes"], codes)
                    post("/connect", {"demo": True})
                    self.assertEqual(post("/issue-scan")["source"], "Simulated vehicle (demo)")
                    post("/quit")
                    thread.join(timeout=5)
                    self.assertFalse(thread.is_alive())
                    self.assertIsNone(server.dashboard.vehicle)
                finally:
                    if thread.is_alive():
                        server.shutdown()
                    server.dashboard.close()

        self.run_adapter(dashboard_test=check_dashboard)

    def test_unreachable_ecu(self):
        result, _ = self.run_adapter("scan", overrides={"0100": "UNABLE TO CONNECT"})
        self.assertEqual(result.returncode, 1)
        self.assertIn("No ECU connection", result.stderr)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
