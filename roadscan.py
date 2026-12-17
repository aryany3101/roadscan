"""Read generic OBD-II codes and record live engine data."""
import argparse
import csv
from datetime import datetime, timezone
import math
from pathlib import Path
import sys
import time

SENSORS = {
    "rpm": "RPM",
    "speed_kmh": "SPEED",
    "coolant_c": "COOLANT_TEMP",
    "load_pct": "ENGINE_LOAD",
    "throttle_pct": "THROTTLE_POS",
    "short_trim_b1_pct": "SHORT_FUEL_TRIM_1",
    "long_trim_b1_pct": "LONG_FUEL_TRIM_1",
    "o2_b1s2_v": "O2_B1S2",
}


class Vehicle:
    def __init__(self, port):
        try:
            import obd
        except ImportError as exc:
            raise RuntimeError("Install the adapter dependency with pip install -r requirements.txt.") from exc
        self.commands = obd.commands
        self.connection = obd.OBD(port, fast=False, timeout=1)
        if not self.connection.is_connected():
            status = self.connection.status()
            self.close()
            raise RuntimeError(f"No ECU connection ({status}). Check the serial port and ignition.")

    def read(self, name):
        response = self.connection.query(self.commands[name])
        return None if response.is_null() else response.value

    def codes(self):
        results = {}
        for label, name, reply_service in (
            ("Stored", "GET_DTC", 0x43),
            ("Pending", "GET_CURRENT_DTC", 0x47),
        ):
            command = self.commands[name]
            # These services have no PID support bits to discover.
            response = self.connection.query(command, force=True)
            # python-OBD may decode adapter text such as NO DATA as an empty list.
            replies = [message for message in response.messages
                       if len(message.data) >= 2 and message.data[0] == reply_service]
            results[label] = command.decode(replies) if replies else None
        return results

    def sample(self, elapsed):
        values = {}
        for field, command in SENSORS.items():
            value = self.read(command)
            values[field] = None if value is None else round(float(value.magnitude), 3)
        return values

    def close(self):
        self.connection.close()


class Demo:
    def codes(self):
        return {label: [("P0141", "Oxygen sensor heater circuit, Bank 1 Sensor 2")]
                for label in ("Stored", "Pending")}

    def sample(self, elapsed):
        return dict(zip(SENSORS, (
            round(1800 + 240 * math.sin(elapsed), 1),
            round(62 + 8 * math.sin(elapsed / 2), 1),
            86, 34, 19, 2.3, -1.6, None,
        )))

    def close(self):
        pass


def report(codes, demo):
    source = "Simulated vehicle" if demo else "Vehicle via generic OBD-II"
    lines = ["# RoadScan diagnostic report", "", f"Source: {source}",
             f"Collected: {datetime.now(timezone.utc).isoformat(timespec='seconds')}", ""]
    for label, entries in codes.items():
        lines.extend([f"## {label} codes", ""])
        if entries is None:
            lines.append("No usable response from the ECU.")
        elif not entries:
            lines.append("The ECU returned no codes for this request.")
        else:
            for code, description in sorted(set(entries)):
                lines.append(f"- {code} — {description or 'Description unavailable'}")
        lines.append("")
    lines.append("A trouble code identifies a condition detected by the ECU. Determining the cause requires further diagnosis.")
    if any(code == "P0141" for entries in codes.values() for code, _ in entries or []):
        lines.extend(["", "P0141 concerns the Bank 1 Sensor 2 oxygen-sensor heater circuit. "
                      "Circuit diagnosis can distinguish sensor, wiring, connector and power-supply faults."])
    return "\n".join(lines) + "\n"


def record(vehicle, path, interval, duration, demo):
    with path.open("x", newline="", encoding="utf-8") as output:
        fields = ["source", "timestamp_utc", "elapsed_s", *SENSORS]
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        started = time.monotonic()
        try:
            while duration is None or time.monotonic() - started < duration:
                tick = time.monotonic()
                elapsed = tick - started
                timestamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
                values = vehicle.sample(elapsed)
                writer.writerow(dict(source="demo" if demo else "vehicle",
                                     timestamp_utc=timestamp, elapsed_s=round(elapsed, 3), **values))
                output.flush()
                print(f"{elapsed:7.1f}s  " + "  ".join(
                    f"{key}={value if value is not None else '—'}" for key, value in values.items()
                ), flush=True)
                next_tick = tick + interval
                if duration is not None:
                    next_tick = min(next_tick, started + duration)
                time.sleep(max(0, next_tick - time.monotonic()))
        except KeyboardInterrupt:
            pass
    print(f"Saved {path}")


def positive(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("Enter a finite number greater than zero.")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    connection = parser.add_mutually_exclusive_group(required=True)
    connection.add_argument("--demo", action="store_true", help="Use simulated data.")
    connection.add_argument("--port", help="ELM327 serial port, such as COM3 or /dev/ttyUSB0.")
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("scan", help="Read stored and pending fault codes.")
    scan.add_argument("--report", type=Path, help="Save a Markdown report to a new file.")
    log = commands.add_parser("log", help="Stream telemetry and save CSV.")
    log.add_argument("--csv", required=True, type=Path)
    log.add_argument("--interval", default=1.0, type=positive, help="Target interval in seconds.")
    log.add_argument("--duration", type=positive, help="Recording time in seconds. Defaults to Ctrl-C.")
    args = parser.parse_args()

    try:
        vehicle = Demo() if args.demo else Vehicle(args.port)
        try:
            if args.command == "scan":
                result = report(vehicle.codes(), args.demo)
                if args.report:
                    with args.report.open("x", encoding="utf-8") as output:
                        output.write(result)
                print(result, end="")
            else:
                record(vehicle, args.csv, args.interval, args.duration, args.demo)
        finally:
            vehicle.close()
    except (RuntimeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
