"""Read-only UDS capability probe for a Discovery 3 PCM.

Not executed here. Requires python-can and python-can-isotp, plus a configured
CAN interface. No key submission, memory write, download, transfer, erase, or
programming request is sent. Service 0x10 changes diagnostic session.
"""

from __future__ import annotations

import argparse
import time

import can
import isotp

PCM_TX = 0x18DA10F1
PCM_RX = 0x18DAF110


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--interface", required=True, help="python-can backend")
    parser.add_argument("--channel", required=True)
    parser.add_argument("--bitrate", type=int, default=500000)
    parser.add_argument(
        "--session",
        action="store_true",
        help="request extended diagnostic session (10 03)",
    )
    args = parser.parse_args()

    bus = can.Bus(interface=args.interface, channel=args.channel, bitrate=args.bitrate)
    address = isotp.Address(
        isotp.AddressingMode.Normal_29bits, txid=PCM_TX, rxid=PCM_RX
    )
    stack = isotp.NotifierBasedCanStack(
        bus=bus,
        notifier=can.Notifier(bus, []),
        address=address,
        params={"tx_padding": 0, "rx_flowcontrol_timeout": 1000},
    )
    stack.start()

    def request(label: str, payload: bytes) -> None:
        stack.send(payload)
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            if stack.available():
                reply = stack.recv()
                print(
                    f"{label}: TX {payload.hex(' ').upper()} "
                    f"RX {reply.hex(' ').upper()}"
                )
                return
            time.sleep(0.01)
        print(f"{label}: TX {payload.hex(' ').upper()} RX timeout")

    try:
        if args.session:
            request("extended-session", bytes.fromhex("10 03"))
        for did in ("F188", "F18C", "2B40"):
            request(f"read-DID-{did}", bytes.fromhex("22 " + did[:2] + " " + did[2:]))
        # Seed requests only. Never submit a key; repeated probes can trigger
        # a lockout, so run each level at most once and only with authorization.
        for level in ("05", "11", "13"):
            request(f"security-seed-level-{level}", bytes.fromhex("27 " + level))
    finally:
        stack.stop()
        bus.shutdown()


if __name__ == "__main__":
    main()
