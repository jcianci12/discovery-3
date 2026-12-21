"""Select a CH9102 serial port, then start the rolling CAN monitor."""

import argparse
import subprocess
import sys
from pathlib import Path

try:
    from serial.tools import list_ports
except ImportError:
    raise SystemExit(
        "pyserial is required: run python -m pip install -r tools/monitor/requirements.txt"
    )


ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / "rolling_capture.py"
DEFAULTS = [
    "--speed",
    "500",
    "--pins",
    "27,26",
    "--tui",
    "--diag-only",
    "--poll-pcm",
    "1.5",
    "--poll-live",
    "0.5",
    "--poll-fuel",
    "0.25",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="check dependencies without opening a port"
    )
    args = parser.parse_args()
    if args.check:
        result = subprocess.run([sys.executable, str(SCRIPT), "--help"], check=False)
        return result.returncode

    ports = list(list_ports.comports())
    matches = [
        p
        for p in ports
        if any(
            key
            in " ".join(filter(None, (p.description, p.manufacturer, p.hwid))).lower()
            for key in ("ch9102", "usb-enhanced-serial")
        )
    ]
    if len(matches) == 1:
        port = matches[0].device
        print(f"Detected {port}: {matches[0].description}")
    else:
        if matches:
            print("More than one CH9102-compatible port found:")
            choices = matches
        else:
            print("No CH9102-compatible port detected. Available ports:")
            choices = ports
        for item in choices:
            print(f"  {item.device}: {item.description}")
        port = input("Enter serial port (for example COM5): ").strip()
        if not port:
            print("No serial port selected.")
            return 2
    return subprocess.call([sys.executable, str(SCRIPT), "--port", port, *DEFAULTS])


if __name__ == "__main__":
    raise SystemExit(main())
