# Discovery 3 PCM monitor

This Windows launcher starts the rolling CAN monitor with the TUI and the PCM,
live-data, and fuel polling settings used by the project.

## Requirements

- Python 3.10 or later
- A LilyGO CAN interface with firmware configured for GPIO 27/26 at 500 kbps
- Python packages in `requirements.txt`

Install packages from the repository root:

```console
python -m pip install -r tools/monitor/requirements.txt
```

## Start

Double-click `Start-D3-Monitor.cmd`. The launcher detects a CH9102 or
USB-Enhanced-SERIAL device. If it finds zero or multiple matches, enter the
correct serial port when prompted.

Command-line equivalent:

```console
python tools/monitor/rolling_capture.py --port COM5 --speed 500 --pins 27,26 --tui --diag-only --poll-pcm 1.5 --poll-live 0.5 --poll-fuel 0.25
```

Use the port shown by Windows; do not assume a fixed COM number. Review all
options with `python tools/monitor/rolling_capture.py --help`. `--poll-pcm`,
`--poll-live`, and `--poll-fuel` send diagnostic requests. Use only when
authorized and safe. Do not use while the vehicle moves.

With `--poll-fuel` enabled, the monitor also polls DID `4926` (temperature-like
byte used by the D564 map) and shows `Calc rail SP (D564 base est.)` alongside
actual `Rail pressure PID 0x23`. This is the state-2/idle D564 base-map
estimate, not the final selected rail target: correction maps and runtime
selector state are unresolved.

Run `Start-D3-Monitor.cmd --check` to check Python imports and display monitor
help without opening a serial port.

Create a desktop shortcut with `powershell -ExecutionPolicy Bypass -File
tools/monitor/create-shortcut.ps1`.
