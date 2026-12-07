#!/usr/bin/env python3
"""Guided Discovery 3 suspension CAN capture workflow."""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
D3CAN = ROOT / "d3can.py"


def countdown(seconds: int, label: str) -> None:
    if seconds <= 0:
        return
    print(f"{label}: waiting {seconds}s")
    for remaining in range(seconds, 0, -1):
        print(f"\r{label}: {remaining:>3}s remaining", end="", flush=True)
        time.sleep(1)
    print()


def run_capture(args: argparse.Namespace, filename: str, duration: float) -> None:
    cmd = [
        sys.executable,
        str(D3CAN),
        "capture",
        "--port",
        args.port,
        "--duration",
        str(duration),
        "--out",
        str(ROOT / filename),
    ]
    if args.print_frames:
        cmd.append("--print-frames")
    print()
    print(f"Capturing -> {filename}")
    subprocess.run(cmd, cwd=ROOT, check=True)


def press_enter(message: str) -> None:
    print()
    input(message + "\nPress Enter when ready...")


def stable_step(args: argparse.Namespace, label: str, filename: str) -> None:
    press_enter(f"Set the vehicle to {label} height and wait for movement to stop.")
    countdown(args.settle, f"{label} settle")
    run_capture(args, filename, args.stable_duration)


def transition_step(args: argparse.Namespace, label: str, filename: str, duration: float) -> None:
    print()
    print(f"Transition capture: {label}")
    print(
        "When you press Enter, the countdown starts. "
        "Press the vehicle height button when it reaches zero."
    )
    input("Press Enter to arm transition capture...")
    countdown(args.transition_countdown, "press height button at zero")
    print("CAPTURING NOW - press the height button now.")
    run_capture(args, filename, duration)
    countdown(args.post_transition_settle, f"post-transition settle")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Guide a Discovery 3 suspension CAN capture session."
    )
    parser.add_argument("--port", default="COM23")
    parser.add_argument("--settle", type=int, default=30, help="seconds to wait after height settles")
    parser.add_argument("--stable-duration", type=float, default=45)
    parser.add_argument(
        "--lower-duration",
        type=float,
        default=15,
        help="seconds for downward transition captures; lowering is usually fast",
    )
    parser.add_argument(
        "--raise-duration",
        type=float,
        default=45,
        help="seconds for upward transition captures; raising may wait on compressor",
    )
    parser.add_argument(
        "--post-transition-settle",
        type=int,
        default=5,
        help="seconds to wait after transition capture before the next prompt",
    )
    parser.add_argument(
        "--transition-countdown",
        type=int,
        default=10,
        help="seconds to count down before each transition capture starts",
    )
    parser.add_argument(
        "--include-raise",
        action="store_true",
        help="after access height, capture raising back to normal and offroad",
    )
    parser.add_argument("--print-frames", action="store_true")
    args = parser.parse_args()

    print("Discovery 3 guided suspension CAN capture")
    print()
    print("Known working setup:")
    print("  Green       -> CAN-H")
    print("  Green/White -> CAN-L")
    print("  Light Blue  -> GND")
    print("  LilyGO      -> TX=GPIO27 RX=GPIO26, 500k")
    print(f"  Serial      -> {args.port}")
    print()
    print("Recommended: avoid touching other controls during stable captures.")

    stable_step(args, "OFFROAD / HIGHEST", "offroad-height.txt")
    transition_step(
        args,
        "OFFROAD/HIGHEST -> NORMAL",
        "lowering-offroad-to-normal.txt",
        args.lower_duration,
    )
    stable_step(args, "NORMAL", "normal-height.txt")
    transition_step(args, "NORMAL -> ACCESS", "lowering-normal-to-access.txt", args.lower_duration)
    stable_step(args, "ACCESS", "access-height.txt")

    if args.include_raise:
        transition_step(args, "ACCESS -> NORMAL", "raising-access-to-normal.txt", args.raise_duration)
        stable_step(args, "NORMAL again", "normal-height-2.txt")
        transition_step(
            args,
            "NORMAL -> OFFROAD/HIGHEST",
            "raising-normal-to-offroad.txt",
            args.raise_duration,
        )
        stable_step(args, "OFFROAD / HIGHEST again", "offroad-height-2.txt")

    print()
    print("Capture session complete.")
    print()
    print("Next command:")
    print(
        "python .\\d3can.py candidates "
        "access=.\\access-height.txt normal=.\\normal-height.txt "
        "offroad=.\\offroad-height.txt --limit 40"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
