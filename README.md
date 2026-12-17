# RoadScan

RoadScan is a local, read-only OBD-II dashboard and CLI. It shows live engine readings and stored and pending trouble codes. The CLI also saves Markdown reports and CSV logs. Everything runs on your computer without an account or API key.

## Watch the symptom report demo

[![Watch the v0.2.0 demo showing a RoadScan report for a mechanic](docs/images/symptom-report-demo.jpg)](https://github.com/aryany3101/roadscan/releases/download/v0.2.0/roadscan-v0.2.0-reference-voice.mp4)

[Watch or download the 69-second demo (MP4)](https://github.com/aryany3101/roadscan/releases/download/v0.2.0/roadscan-v0.2.0-reference-voice.mp4) to see how to select a symptom, optionally scan for fault codes, and export a report to share with a mechanic.

## Dashboard preview

![RoadScan showing live readings from the virtual ELM327 adapter](docs/images/live-readings.jpg)

## Quick start

Install Python 3.10 or newer. On macOS, you can open **RoadScan.app** from Finder. Keep it beside `dashboard.py`. Choose **Open Demo** to explore the dashboard or **Install Adapter Support** to set up a vehicle connection.

You can also start the dashboard from the project folder on macOS, Linux, or Windows:

```sh
python3 dashboard.py
```

On Windows, use `py dashboard.py`. In the browser, click **Try demo** to see simulated readings and codes. Click **Quit dashboard** to release the adapter and stop the local server.

## Set up adapter support

Use an ELM327-compatible USB or Bluetooth Classic adapter that exposes a serial port. Install the Python dependencies from the project folder:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python dashboard.py
```

Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe dashboard.py
```

With the vehicle parked, plug in the adapter and switch on the ignition. Enter its serial port in RoadScan and click **Connect**. Common port names include `/dev/cu.usbserial-…` on macOS, `/dev/ttyUSB0` on Linux, and `COM3` on Windows. **Refresh codes** reruns both fault-code requests.

RoadScan queries generic engine diagnostics via [python-OBD](https://python-obd.readthedocs.io/en/latest/Command%20Tables/). Readings depend on the PIDs supported by the ECU. Manufacturer-specific modules such as ABS and airbags are outside the current scope. Physical vehicle and adapter compatibility still needs hardware verification.

## Report a car issue

Open **Report a car issue** in the dashboard, choose a symptom, and add any observations you want to share. **Download report** saves a plain-text file you can send to a mechanic. No adapter is needed to export observations.

To attach stored and pending trouble codes, connect your adapter and select **Include a fresh OBD-II scan** before downloading. The report records which requests gave no usable reply and labels demo scans as simulated. Generic OBD-II coverage is listed in the report.

## CLI reports and logs

Run these with the environment from setup. Replace the example port with yours.

```sh
python roadscan.py --port /dev/ttyUSB0 scan --report vehicle-report.md
python roadscan.py --port /dev/ttyUSB0 log --csv vehicle-log.csv --duration 120
```

For a hardware-free CLI preview, use `python roadscan.py --demo scan`. Press Ctrl-C to end a recording early. Use a fresh filename for each report or log. A blank CSV field indicates an unavailable reading. A trouble code describes a condition detected by the ECU and may have multiple causes.

## Test with the virtual ELM327

These tests require **macOS or Linux**, a local loopback connection, and the dependencies from [adapter setup](#set-up-adapter-support). The simulator exposes a Unix pseudo-terminal. RoadScan opens it through the same serial code it uses for a real adapter.

### Run the automated tests

From the project root, with the virtual environment active:

```sh
python -m unittest discover -s tests -v
```

The suite checks CLI and dashboard HTTP connections, decoded CAN telemetry, stored and pending codes, missing replies, and connection failure.

### Test manually in the browser

1. In one terminal, run `python tests/virtual_elm327.py`. Copy the printed port and leave the simulator running.
2. In another terminal, activate `.venv` and run `python dashboard.py`. The dashboard opens in your browser.
3. Paste the printed port into **Adapter port** and click **Connect**.
4. Confirm that the dashboard shows **2,000 rpm**, **70 km/h**, and **88 °C**. The simulator supplies fixed readings, so watch the **Updated** timestamp to confirm polling.
5. Confirm **P0141** under **Stored** and **P0300** under **Pending**. Click **Refresh codes** to rescan.
6. Click **Disconnect** and confirm that the readings clear. Click **Quit dashboard**, then stop the simulator with Ctrl-C.

![RoadScan displaying stored P0141 and pending P0300 from the virtual adapter](docs/images/fault-codes.jpg)

## License

[MIT](LICENSE)
