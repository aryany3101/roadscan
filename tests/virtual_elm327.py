"""Small ISO 15765-4 ELM327 simulator for macOS and Linux."""
from contextlib import contextmanager
import os
import select
import threading

if os.name == "posix":
    import pty

# ISO 15765-4 CAN replies with ELM327 headers enabled.
REPLIES = {
    "0100": "7E8 06 41 00 9E 18 88 00",
    "0101": "7E8 06 41 01 81 00 00 00",
    "0104": "7E8 03 41 04 80",
    "0105": "7E8 03 41 05 80",
    "0106": "7E8 03 41 06 80",
    "0107": "7E8 03 41 07 80",
    "010C": "7E8 04 41 0C 1F 40",
    "010D": "7E8 03 41 0D 46",
    "0111": "7E8 03 41 11 33",
    "0115": "7E8 04 41 15 64 80",
    "03": "7E8 04 43 01 01 41",
    "07": "7E8 02 47 00",
    "ATZ": "ELM327 v1.5",
    "ATRV": "12.6V",
    "ATDPN": "A6",
    "ATE0": "OK",
    "ATH1": "OK",
    "ATL0": "OK",
    "ATSP0": "OK",
}


@contextmanager
def virtual_adapter(overrides=None):
    if os.name != "posix":
        raise RuntimeError("The virtual adapter requires macOS or Linux.")
    master, slave = pty.openpty()
    stop = threading.Event()
    replies = REPLIES | (overrides or {})
    requests = set()

    def serve():
        pending = b""
        while not stop.is_set():
            if not select.select([master], [], [], 0.05)[0]:
                continue
            pending += os.read(master, 256)
            while b"\r" in pending:
                raw, pending = pending.split(b"\r", 1)
                command = raw.decode("ascii", errors="replace").strip().replace(" ", "")
                requests.add(command)
                reply = replies.get(command, "NO DATA")
                os.write(master, (reply + "\r>").encode("ascii"))

    worker = threading.Thread(target=serve, daemon=True)
    worker.start()
    try:
        yield os.ttyname(slave), requests
    finally:
        stop.set()
        worker.join()
        os.close(master)
        os.close(slave)


def main():
    with virtual_adapter({"07": "7E8 04 47 01 03 00"}) as (port, _):
        print(f"Adapter port: {port}", flush=True)
        print("Keep this window open. Press Ctrl-C to stop the simulator.", flush=True)
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
