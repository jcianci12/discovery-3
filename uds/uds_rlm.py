#!/usr/bin/env python3
"""
UDS-over-CAN tool for Discovery 3 RLM (Air Suspension ECU).

Uses LilyGO ESP32 CAN interface over serial to send UDS (ISO 14229)
diagnostic requests and parse responses.

Usage:
  # Test basic connectivity
  python uds_rlm.py --port COM23 --scan

  # Read VIN from RLM
  python uds_rlm.py --port COM23 --read-did F190

  # Enter extended diagnostic session
  python uds_rlm.py --port COM23 --session extended

  # Interactive UDS shell
  python uds_rlm.py --port COM23 --shell
"""

from __future__ import annotations

import argparse
import re
import struct
import sys
import time
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

try:
    import serial
except ImportError:
    sys.exit("pyserial required: pip install pyserial")

# ============================================================================
# Constants
# ============================================================================

# UDS Service IDs
UDS_SID_DIAGNOSTIC_SESSION_CONTROL = 0x10
UDS_SID_ECU_RESET = 0x11
UDS_SID_READ_DATA_BY_IDENTIFIER = 0x22
UDS_SID_SECURITY_ACCESS = 0x27
UDS_SID_IO_CONTROL_BY_ID = 0x2F
UDS_SID_ROUTINE_CONTROL = 0x31
UDS_SID_TESTER_PRESENT = 0x3E

# UDS Session Types
SESSION_DEFAULT = 0x01
SESSION_PROGRAMMING = 0x02
SESSION_EXTENDED = 0x03

# Security Access Levels
SECURITY_REQUEST_SEED = 0x01
SECURITY_SEND_KEY = 0x02

# IO Control
IOCTL_RETURN_CONTROL = 0x00
IOCTL_RESET_TO_DEFAULT = 0x01
IOCTL_FREEZE_CURRENT = 0x02
IOCTL_SHORT_TERM_ADJUST = 0x03

# ISO-TP
ISOTP_SINGLE_FRAME = 0x00
ISOTP_FIRST_FRAME = 0x10
ISOTP_CONSECUTIVE_FRAME = 0x20
ISOTP_FLOW_CONTROL = 0x30

# UDS Negative Response
UDS_NEGATIVE_RESPONSE = 0x7F

# CAN Diagnostic ID candidates for Discovery 3 RLM
# Format: (request_id, response_id, extended, description, speed_kbps)
DIAGNOSTIC_CAN_IDS = [
    # 29-bit from VERONA config (L319 MY05 RLM_SYSTEM_A_1)
    (
        0x18DA2B33,
        0x18DA332B,
        True,
        "29-bit: 0x18DA2B33 (VERONA src=0x33 tgt=0x2B)",
        500,
    ),
    # 11-bit from SPA/JLR5E RLM.xml for RLM_SYSTEM_A_2 (L319 MY10+)
    (0x7D3, 0x7DB, False, "11-bit: 0x7D3/0x7DB (VERONA MY10+ RLM)", 500),
    (0x7DB, 0x7D3, False, "11-bit: 0x7DB/0x7D3 (VERONA MY10+ reversed)", 500),
    # 11-bit candidates
    (0x742, 0x74A, False, "11-bit: 0x742/0x74A (RLM on MS-CAN 125kbps)", 125),
    (0x740, 0x748, False, "11-bit: 0x740/0x748 (common Ford/JLR physical)", 500),
    (0x7E0, 0x7E8, False, "11-bit: 0x7E0/0x7E8 (standard OBD-II physical)", 500),
    (0x720, 0x728, False, "11-bit: 0x720/0x728", 500),
    (0x760, 0x768, False, "11-bit: 0x760/0x768", 500),
    # 29-bit functional
    (0x18DA00F1, 0x18DAF100, True, "29-bit: 0x18DA00F1 (functional broadcast)", 500),
]

# LilyGO firmware frame regex
FRAME_RE = re.compile(
    r"^(?P<t>\d+)\s+ID=(?P<id>0x[0-9A-Fa-f]+)\s+DLC=(?P<dlc>\d+)\s+"
    r"DATA=(?P<data>[0-9A-Fa-f ]+?)(?:\s+(?P<ext>EXT))?\s*$"
)

ALT_FRAME_RE = re.compile(
    r"^(?P<t>\d+)\s+-\s+(?P<id>[0-9A-Fa-f]+)\s+(?P<ext>[SX])\s+\d+\s+"
    r"(?P<dlc>\d+)(?:\s+(?P<data>[0-9A-Fa-f ]+))?\s*$"
)


# ============================================================================
# Data Classes
# ============================================================================


@dataclass
class CANFrame:
    can_id: int
    data: bytes
    extended: bool = False
    timestamp: float = 0.0

    @property
    def id_hex(self) -> str:
        w = 8 if self.extended else 3
        return f"0x{self.can_id:0{w}X}"

    @property
    def data_hex(self) -> str:
        return " ".join(f"{b:02X}" for b in self.data)


@dataclass
class UDSResponse:
    service_id: int
    data: bytes
    raw_frame: CANFrame | None = None

    @property
    def is_negative(self) -> bool:
        return self.service_id == UDS_NEGATIVE_RESPONSE

    @property
    def nrc(self) -> int | None:
        """Negative Response Code (if negative response)."""
        if self.is_negative and len(self.data) >= 2:
            return self.data[1]
        return None

    @property
    def nrc_name(self) -> str:
        nrc_names = {
            0x10: "General Reject",
            0x11: "Service Not Supported",
            0x12: "Sub-Function Not Supported",
            0x13: "Invalid Format",
            0x22: "Conditions Not Correct",
            0x24: "Request Sequence Error",
            0x31: "Request Out Of Range",
            0x33: "Security Access Denied",
            0x35: "Invalid Key",
            0x36: "Exceeded Number Of Attempts",
            0x37: "Required Time Delay Not Expired",
            0x7E: "Sub-Function Not Supported In Active Session",
            0x7F: "Service Not Supported In Active Session",
        }
        return nrc_names.get(self.nrc or 0, f"Unknown (0x{self.nrc:02X})")


# ============================================================================
# LilyGO CAN Interface
# ============================================================================


class LilyGOCAN:
    """Serial interface to LilyGO ESP32 CAN board."""

    def __init__(
        self,
        port: str = "COM23",
        baud: int = 115200,
        tx_pin: int = 27,
        rx_pin: int = 26,
        speed: int = 500,
        timeout: float = 0.1,
    ):
        self.port = port
        self.baud = baud
        self.tx_pin = tx_pin
        self.rx_pin = rx_pin
        self.speed = speed
        self.timeout = timeout
        self._ser: serial.Serial | None = None
        self._recv_thread: threading.Thread | None = None
        self._frames: list[CANFrame] = []
        self._lock = threading.Lock()
        self._running = False
        self._last_alt_t_us: int | None = None

    def connect(self) -> bool:
        """Open serial port and configure CAN mode."""
        print(f"Connecting to {self.port} at {self.baud} baud...")
        try:
            self._ser = serial.Serial(self.port, self.baud, timeout=self.timeout)
        except serial.SerialException as e:
            print(f"ERROR: Cannot open {self.port}: {e}")
            return False

        # Reset
        self._ser.dtr = False
        self._ser.rts = False
        time.sleep(0.5)
        self._ser.reset_input_buffer()

        # Configure CAN
        commands = [
            "mode normal",
            f"pins {self.tx_pin} {self.rx_pin}",
            f"speed {self.speed}",
            "start",
        ]
        for cmd in commands:
            self._send_cmd(cmd)
            self._drain(0.3)

        self._running = True
        self._recv_thread = threading.Thread(target=self._recv_loop, daemon=True)
        self._recv_thread.start()

        print(
            f"Connected. CAN: normal, TX=GPIO{self.tx_pin}, RX=GPIO{self.rx_pin}, {self.speed}kbps"
        )
        return True

    def disconnect(self):
        """Stop CAN and close serial."""
        self._running = False
        if self._recv_thread:
            self._recv_thread.join(timeout=1.0)
        if self._ser and self._ser.is_open:
            self._send_cmd("stop")
            time.sleep(0.1)
            self._ser.close()
        print("Disconnected.")

    def _send_cmd(self, cmd: str):
        """Send a command to the LilyGO firmware."""
        if self._ser and self._ser.is_open:
            self._ser.write((cmd + "\n").encode("ascii"))
            self._ser.flush()

    def _drain(self, seconds: float):
        """Read and discard serial data for a duration."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self._ser and self._ser.is_open:
                self._ser.read(4096)

    def _recv_loop(self):
        """Background thread: read serial and parse CAN frames."""
        buf = ""
        while self._running:
            try:
                if self._ser and self._ser.is_open:
                    chunk = self._ser.read(4096).decode("utf-8", errors="replace")
                    if chunk:
                        buf += chunk
                        while "\n" in buf:
                            line, buf = buf.split("\n", 1)
                            frame = self._parse_line(line.strip())
                            if frame:
                                with self._lock:
                                    self._frames.append(frame)
            except (OSError, serial.SerialException):
                break

    def _parse_line(self, line: str) -> CANFrame | None:
        """Parse a CAN frame from a LilyGO serial line."""
        m = FRAME_RE.match(line)
        if m:
            try:
                data = bytes(int(b, 16) for b in m.group("data").split())
            except ValueError:
                return None
            if len(data) != int(m.group("dlc")):
                return None
            return CANFrame(
                can_id=int(m.group("id"), 16),
                data=data,
                extended=bool(m.group("ext")),
                timestamp=float(m.group("t")) / 1000.0,
            )

        m = ALT_FRAME_RE.match(line)
        if not m:
            return None
        t_us = int(m.group("t"))
        if self._last_alt_t_us is not None and t_us < self._last_alt_t_us:
            return None
        self._last_alt_t_us = t_us
        data_text = m.group("data") or ""
        try:
            data = bytes(int(b, 16) for b in data_text.split())
        except ValueError:
            return None
        if len(data) != int(m.group("dlc")):
            return None
        return CANFrame(
            can_id=int(m.group("id"), 16),
            data=data,
            extended=m.group("ext").upper() == "X",
            timestamp=t_us / 1_000_000.0,
        )

    def send_frame(self, can_id: int, data: bytes, extended: bool = True) -> bool:
        """Send a CAN frame. Returns True if TX reported OK."""
        if not self._ser or not self._ser.is_open:
            return False

        id_str = f"{can_id:X}"
        data_str = " ".join(f"{b:02X}" for b in data)
        cmd = f"tx {id_str} {data_str}"

        self._send_cmd(cmd)
        time.sleep(0.05)  # Wait for TX to complete

        # Before the receive thread starts, command setup code drains directly.
        # After connect(), the receive thread owns serial reads; reading here too
        # can split lines and lose diagnostic responses on Windows.
        if not self._running:
            self._drain(0.15)
        return True

    def clear_rx_buffer(self):
        """Clear accumulated received frames."""
        with self._lock:
            self._frames.clear()

    def set_speed(self, speed_kbps: int):
        """Change CAN bus speed."""
        self.speed = speed_kbps
        self._send_cmd(f"speed {speed_kbps}")
        time.sleep(0.3)
        self._send_cmd("start")
        time.sleep(0.2)
        self.clear_rx_buffer()

    def get_frames(self, can_id: int | None = None) -> list[CANFrame]:
        """Get received frames, optionally filtered by CAN ID."""
        with self._lock:
            frames = list(self._frames)
        if can_id is not None:
            frames = [f for f in frames if f.can_id == can_id]
        return frames

    def wait_for_response(
        self, rx_id: int, timeout: float = 2.0, min_frames: int = 1
    ) -> list[CANFrame]:
        """Wait for frames from a specific CAN ID."""
        start = time.monotonic()
        while time.monotonic() - start < timeout:
            frames = self.get_frames(rx_id)
            if len(frames) >= min_frames:
                return frames
            time.sleep(0.01)
        return []


# ============================================================================
# ISO-TP Transport Layer
# ============================================================================


class ISOTP:
    """ISO 15765-2 transport layer over CAN."""

    def __init__(self, can: LilyGOCAN, tx_id: int, rx_id: int, extended: bool = True):
        self.can = can
        self.tx_id = tx_id
        self.rx_id = rx_id
        self.extended = extended
        self._recv_buf: dict[int, bytearray] = {}  # buffer per source address
        self._recv_total: dict[int, int] = {}
        self._padding = 0xAA

    def send(self, data: bytes) -> bool:
        """Send data over ISO-TP, handling multi-frame if needed."""
        self.can.clear_rx_buffer()
        length = len(data)

        if length <= 7:
            # Single frame
            frame = bytes([length]) + data
            frame = self._pad_frame(frame)
            return self.can.send_frame(self.tx_id, frame, self.extended)
        else:
            # Multi-frame: First Frame
            ff = bytes([0x10 | ((length >> 8) & 0x0F), length & 0xFF]) + data[:6]
            ff = self._pad_frame(ff)
            if not self.can.send_frame(self.tx_id, ff, self.extended):
                return False

            # Wait for Flow Control
            fc = self.can.wait_for_response(self.rx_id, timeout=1.0)
            if not fc:
                print("  No flow control received!")
                return False
            # Parse flow control (simplified — just continue)
            # Flow control: [0x30, block_size, separation_time_min]
            fc_data = fc[0].data
            if fc_data[0] & 0xF0 != 0x30:
                print(f"  Unexpected flow control: {fc[0].data_hex}")
                return False

            block_size = fc_data[1] if len(fc_data) > 1 else 0
            # separation_time = fc_data[2] if len(fc_data) > 2 else 0

            # Consecutive frames
            seq = 1
            offset = 6
            while offset < length:
                chunk = data[offset : offset + 7]
                cf = bytes([0x20 | (seq & 0x0F)]) + chunk
                cf = self._pad_frame(cf)
                if not self.can.send_frame(self.tx_id, cf, self.extended):
                    return False
                seq = (seq + 1) & 0x0F
                offset += 7
                time.sleep(0.01)

                # Flow control pacing
                if block_size and (seq % block_size == 0):
                    time.sleep(0.02)

            return True

    def recv(self, timeout: float = 2.0) -> bytes | None:
        """Receive an ISO-TP message, reassembling if multi-frame."""
        frames = self.can.wait_for_response(self.rx_id, timeout=timeout, min_frames=1)
        if not frames:
            return None

        # Check for UDS negative response in single frame
        for frame in frames:
            pci = frame.data[0] >> 4
            if pci == 0:  # Single frame
                length = frame.data[0] & 0x0F
                return frame.data[1 : 1 + length]
            elif pci == 1:  # First frame
                total_len = ((frame.data[0] & 0x0F) << 8) | frame.data[1]
                buf = bytearray(frame.data[2:8])
                # Wait for remaining consecutive frames
                start = time.monotonic()
                while len(buf) < total_len:
                    if time.monotonic() - start > timeout:
                        break
                    more = self.can.get_frames(self.rx_id)
                    for mf in more:
                        if mf.data[0] >> 4 == 2:  # Consecutive frame
                            buf.extend(mf.data[1:])
                    time.sleep(0.01)
                return bytes(buf[:total_len])

        return None

    def _pad_frame(self, data: bytes) -> bytes:
        """Pad CAN frame to 8 bytes."""
        if len(data) < 8:
            return data + bytes([self._padding] * (8 - len(data)))
        return data[:8]


# ============================================================================
# UDS Client
# ============================================================================


class UDSClient:
    """UDS (ISO 14229) diagnostic client."""

    def __init__(self, isotp: ISOTP, verbose: bool = True):
        self.isotp = isotp
        self.verbose = verbose
        self.current_session: int = 0
        self._tester_present_active = False

    def _log(self, msg: str):
        if self.verbose:
            print(msg)

    def _send_request(self, service: int, data: bytes = b"") -> UDSResponse | None:
        """Send a UDS request and return the response."""
        request = bytes([service]) + data
        self._log(f">> {self._format_uds(request)}")
        if not self.isotp.send(request):
            return None
        response = self.isotp.recv(timeout=3.0)
        if response is None:
            self._log("<< (no response)")
            return None
        self._log(f"<< {self._format_uds(response)}")
        return UDSResponse(
            service_id=response[0] if response else 0,
            data=response,
        )

    def _format_uds(self, data: bytes) -> str:
        """Format UDS data for display."""
        hex_str = " ".join(f"{b:02X}" for b in data)
        service_id = data[0] if data else 0
        service_names = {
            0x10: "DiagSessionControl",
            0x11: "ECUReset",
            0x22: "ReadDataById",
            0x27: "SecurityAccess",
            0x2F: "IOControlById",
            0x31: "RoutineControl",
            0x3E: "TesterPresent",
            0x7F: "NegativeResponse",
        }
        name = service_names.get(service_id & 0x7F, "Unknown")
        if service_id == 0x7F and len(data) >= 3:
            nrc = data[2]
            return f"{hex_str} ({name}: {data[1]:02X}, NRC=0x{nrc:02X})"
        return f"{hex_str} ({name})"

    # --- UDS Services ---

    def tester_present(
        self, suppress_response: bool = False, timeout: float = 2.0
    ) -> bool:
        """Send TesterPresent to keep session alive."""
        request = bytes([UDS_SID_TESTER_PRESENT, 0x00])
        self._log(f">> {self._format_uds(request)}")
        self.isotp.send(request)
        if not suppress_response:
            response = self.isotp.recv(timeout=timeout)
            if response:
                self._log(f"<< {self._format_uds(response)}")
                return response[0] == 0x7E
            return False
        return True

    def diagnostic_session_control(self, session_type: int = SESSION_EXTENDED) -> bool:
        """Request a diagnostic session."""
        self._log(f"--- Requesting session: {self._session_name(session_type)} ---")
        resp = self._send_request(
            UDS_SID_DIAGNOSTIC_SESSION_CONTROL, bytes([session_type])
        )
        if resp is None:
            return False
        if resp.is_negative:
            self._log(f"  FAILED: {resp.nrc_name}")
            return False
        self.current_session = session_type
        self._log(f"  OK: {self._session_name(session_type)} session active")
        return True

    def security_access_request_seed(self, level: int = 1) -> tuple[int, bytes] | None:
        """Request security seed. Returns (security_level, seed_bytes) or None."""
        self._log(f"--- Requesting security seed (level {level}) ---")
        resp = self._send_request(UDS_SID_SECURITY_ACCESS, bytes([level]))
        if resp is None:
            return None
        if resp.is_negative:
            self._log(f"  FAILED: {resp.nrc_name}")
            return None
        seed = resp.data[2:] if len(resp.data) > 2 else b""
        seed_hex = " ".join(f"{b:02X}" for b in seed)
        self._log(
            f"  Seed: {seed_hex} (level {(resp.data[1] & 0x7F) if len(resp.data) > 1 else '?'})"
        )
        return (level, seed)

    def security_access_send_key(self, level: int, key: bytes) -> bool:
        """Send computed security key."""
        request = bytes([level + 1]) + key  # Send key is always seed_level + 1
        resp = self._send_request(UDS_SID_SECURITY_ACCESS, request)
        if resp is None:
            return False
        if resp.is_negative:
            self._log(f"  FAILED: {resp.nrc_name}")
            return False
        self._log("  Security access granted!")
        return True

    def read_data_by_identifier(self, did: int) -> bytes | None:
        """Read a Data Identifier (DID)."""
        did_bytes = struct.pack(">H", did)  # Big-endian 16-bit
        resp = self._send_request(UDS_SID_READ_DATA_BY_IDENTIFIER, did_bytes)
        if resp is None:
            return None
        if resp.is_negative:
            self._log(f"  FAILED: {resp.nrc_name}")
            return None
        result = resp.data[2:] if len(resp.data) > 2 else b""
        self._log(f"  Data: {' '.join(f'{b:02X}' for b in result)}")
        return result

    def io_control_by_id(
        self,
        control_id: int,
        control_byte: int = IOCTL_SHORT_TERM_ADJUST,
        control_data: bytes = b"",
    ) -> bytes | None:
        """IO Control by Identifier."""
        id_bytes = struct.pack(">H", control_id)  # Big-endian 16-bit
        request = id_bytes + bytes([control_byte]) + control_data
        resp = self._send_request(UDS_SID_IO_CONTROL_BY_ID, request)
        if resp is None:
            return None
        if resp.is_negative:
            self._log(f"  FAILED: {resp.nrc_name}")
            return None
        result = resp.data[3:] if len(resp.data) > 3 else b""
        return result

    def _session_name(self, session: int) -> str:
        return {0x01: "Default", 0x02: "Programming", 0x03: "Extended"}.get(
            session, f"0x{session:02X}"
        )


# ============================================================================
# FORD_COMMON_14229_SECURITY Algorithm (STUB — needs implementation)
# ============================================================================


# ============================================================================
# FORD_COMMON_14229_SECURITY — KeyGenMkI Algorithm
# Source: jakka351/Ford-ECU-Bruteforcer (GitHub)
# Confirmed: SecAlg.dll LFSR seed 0xC541A9 at offset 0xD07C
# ============================================================================

# Known Ford 5-char ASCII key strings

# RLM-specific keys extracted from Security.exml (DC0031/DC0032)
RLM_DIAG_KEY = [0x78, 0x77, 0x68, 0x6B, 0x53]  # Diagnostic access
RLM_PROG_KEY = [0x77, 0x87, 0xA5, 0x86, 0xA3]  # Programming access

FORD_KEY_BAG = [
    "COLIN",
    "DIODE",
    "Rowan",
    "JAMES",
    "Bosch",
    "Flash",
    "FAITH",
    "TAMER",
    "REMAT",
    "LAURA",
    "SAMMY",
    "conti",
    "Lupin",
    "BOSEX",
    "nowaR",
    "PANDA",
    "Jesus",
    "GANES",
    "Janis",
    "BOSCH",
    "ARIAN",
    "DRIFT",
    "BroWn",
    "JaMes",
    "kbobA",
    "MACOM",
    "SKAND",
    "WALy",
    "euHUN",
    "MErM",
    "Carol",
    "BradW",
    "OUtTY",
    "slIor",
    "pEde",
]


def _ford_keygen_mk1(seed: int, k0: int, k1: int, k2: int, k3: int, k4: int) -> int:
    """Ford KeyGenMkI — 24-bit LFSR seed->key algorithm."""
    sknum13 = (seed >> 0x10) & 0xFF
    b2 = (seed >> 8) & 0xFF
    b3 = seed & 0xFF

    sknum6 = (sknum13 << 0x10) + (b2 << 8) + b3
    sknum7 = (
        (sknum6 & 0xFF0000) >> 0x10
        | (sknum6 & 0xFF00)
        | k0 << 0x18
        | (sknum6 & 0xFF) << 0x10
    )
    sknum7 &= 0xFFFFFFFF

    sknum8 = 0xC541A9  # LFSR initial state

    for i in range(0x20):
        bit = (sknum7 >> i) & 1
        lsb = sknum8 & 1
        feedback = bit ^ lsb
        prev = sknum8
        sknum8 = (feedback << 0x17) | (sknum8 >> 1)
        p1 = ((sknum8 & 0x100000) >> 0x14) ^ ((prev & 0x800000) >> 0x17)
        p2 = ((sknum8 >> 1 & 0x8000) >> 0xF) ^ ((prev & 0x800000) >> 0x17)
        p3 = ((sknum8 >> 1 & 0x1000) >> 0xC) ^ ((prev & 0x800000) >> 0x17)
        p4 = ((sknum8 >> 1 & 0x20) >> 5) ^ ((prev & 0x800000) >> 0x17)
        p5 = ((sknum8 >> 1 & 0x8) >> 3) ^ ((prev & 0x800000) >> 0x17)
        sknum8 = (
            (sknum8 & 0xEF6FD7)
            | (p1 << 0x14)
            | (p2 << 0xF)
            | (p3 << 0xC)
            | (0x20 * p4)
            | (8 * p5)
        )
        sknum8 &= 0xFFFFFF

    combined = k4 << 0x18 | k3 << 0x10 | k1 | k2 << 8
    for j in range(0x20):
        bit = (combined >> j) & 1
        lsb = sknum8 & 1
        feedback = bit ^ lsb
        prev = sknum8
        sknum8 = (feedback << 0x17) | (sknum8 >> 1)
        p1 = ((sknum8 & 0x100000) >> 0x14) ^ ((prev & 0x800000) >> 0x17)
        p2 = ((sknum8 >> 1 & 0x8000) >> 0xF) ^ ((prev & 0x800000) >> 0x17)
        p3 = ((sknum8 >> 1 & 0x1000) >> 0xC) ^ ((prev & 0x800000) >> 0x17)
        p4 = ((sknum8 >> 1 & 0x20) >> 5) ^ ((prev & 0x800000) >> 0x17)
        p5 = ((sknum8 >> 1 & 0x8) >> 3) ^ ((prev & 0x800000) >> 0x17)
        sknum8 = (
            (sknum8 & 0xEF6FD7)
            | (p1 << 0x14)
            | (p2 << 0xF)
            | (p3 << 0xC)
            | (0x20 * p4)
            | (8 * p5)
        )
        sknum8 &= 0xFFFFFF

    return (
        (sknum8 & 0xF0000) >> 0x10
        | 0x10 * (sknum8 & 0xF)
        | ((sknum8 & 0xF00000) >> 0x14 | (sknum8 & 0xF000) >> 8) << 8
        | (sknum8 & 0xFF0) >> 4 << 0x10
    ) & 0xFFFFFF


def ford_compute_key_bytes(seed_bytes: bytes, key_bytes: bytes) -> bytes:
    """Compute 3-byte key from 3-byte seed and 5-byte secret."""
    if len(seed_bytes) < 3:
        raise ValueError("seed must contain at least 3 bytes")
    if len(key_bytes) != 5:
        raise ValueError("Ford KeyGenMkI secret must be exactly 5 bytes")
    s = (seed_bytes[0] << 16) | (seed_bytes[1] << 8) | seed_bytes[2]
    r = _ford_keygen_mk1(s, *key_bytes)
    return bytes([(r >> 16) & 0xFF, (r >> 8) & 0xFF, r & 0xFF])


def ford_compute_key(seed_bytes: bytes, key_string: str) -> bytes:
    """Compute 3-byte key from 3-byte seed and 5-char key string."""
    return ford_compute_key_bytes(seed_bytes, key_string[:5].encode("latin-1"))


def ford_common_14229_compute_key(seed: bytes, security_level: int = 1) -> bytes | None:
    """
    Try all known Ford key strings against a seed.
    Returns first match, or None if no key works.
    This is a brute-force approach — for production use, find the
    specific key string for your ECU.
    """
    # This stub now calls the real algorithm
    # In interactive mode, the caller will iterate through FORD_KEY_BAG
    return None  # Use try_ford_keybag() instead


def try_ford_keybag(
    seed: bytes, key_bag: list[str] | None = None
) -> list[tuple[str, bytes]]:
    """Generate all possible keys for a given seed using the key bag."""
    candidates: list[tuple[str, bytes]] = [
        ("RLM_DIAG_DC0032", bytes(RLM_DIAG_KEY)),
        ("RLM_PROG_DC0031", bytes(RLM_PROG_KEY)),
    ]
    if key_bag is None:
        key_bag = FORD_KEY_BAG
    candidates.extend((key_str, key_str[:5].encode("latin-1")) for key_str in key_bag)

    results = []
    seen: set[bytes] = set()
    for name, key_bytes in candidates:
        if len(key_bytes) == 5 and key_bytes not in seen:
            seen.add(key_bytes)
            k = ford_compute_key_bytes(seed, key_bytes)
            results.append((name, k))
    return results


# Monkey-patch UDSClient to support keybag brute-force
def _security_access_with_keybag(self, level: int = 1) -> bool:
    """Request seed, try all keys in keybag, submit until one works."""
    seed_result = self.security_access_request_seed(level)
    if seed_result is None:
        return False
    _, seed = seed_result

    if len(seed) < 3:
        self._log(f"  Seed too short: {len(seed)} bytes")
        return False

    seed_3 = seed[:3]
    candidates = try_ford_keybag(seed_3)
    self._log(f"  Trying {len(candidates)} known keys from keybag...")

    for key_str, computed_key in candidates:
        if self.security_access_send_key(level, computed_key):
            self._log(f"  >>> UNLOCKED with key '{key_str}'!")
            return True

    self._log(f"  All {len(candidates)} keys failed.")
    return False


# Attach to UDSClient
UDSClient.security_access_with_keybag = _security_access_with_keybag


# ============================================================================
# Diagnostics Scanner
# ============================================================================


def scan_can_ids(can: "LilyGOCAN", test_ids: list) -> tuple[int, int, bool] | None:
    """Try each CAN ID pair to find which one the RLM responds on."""
    print("\n" + "=" * 60)
    print("SCANNING FOR RLM DIAGNOSTIC CAN ID")
    print("=" * 60)
    print(f"Trying {len(test_ids)} CAN ID combinations...\n")

    for entry in test_ids:
        tx_id, rx_id, extended, desc = entry[0], entry[1], entry[2], entry[3]
        speed = entry[4] if len(entry) > 4 else 500

        # Switch CAN speed if needed
        if speed != can.speed:
            print(f"  Switching to {speed} kbps...")
            can.set_speed(speed)

        print(f"Testing: {desc}")
        isotp = ISOTP(can, tx_id, rx_id, extended=extended)
        uds = UDSClient(isotp, verbose=False)

        # Send TesterPresent
        request = bytes([UDS_SID_TESTER_PRESENT, 0x00])
        isotp.send(request)
        response = isotp.recv(timeout=1.5)

        if response:
            resp = UDSResponse(
                service_id=response[0],
                data=response,
            )
            if not resp.is_negative or resp.nrc != 0x11:  # Not "Service Not Supported"
                print(f"  >>> RESPONSE! {uds._format_uds(response)}")
                print(f"  >>> RLM found at TX=0x{tx_id:X} RX=0x{rx_id:X} ({speed}kbps)")
                return (tx_id, rx_id, extended)
            else:
                print(
                    f"  Response (but service not supported): {uds._format_uds(response)}"
                )
        else:
            print(f"  No response")

    print("\nNo RLM response on any tested CAN ID. Check:")
    print("  - Ignition ON")
    print("  - Correct CAN bus (try both HS-CAN pins 6+14 and MS-CAN pins 3+11)")
    print("  - RLM is powered and awake")
    return None


def scan_dids(uds: UDSClient, did_range: list[int]):
    """Scan a range of DIDs to see which are readable."""
    print("\n" + "=" * 60)
    print("SCANNING DIDs")
    print("=" * 60)
    found = []
    for did in did_range:
        result = uds.read_data_by_identifier(did)
        if result is not None:
            found.append((did, result))
        time.sleep(0.05)
    return found


def auto_discover_and_scan(can: LilyGOCAN):
    """Full auto-discovery: find RLM, unlock, scan everything."""
    print("\n" + "=" * 60)
    print("AUTO-DISCOVERY MODE")
    print("=" * 60)

    # Step 1: Find RLM
    result = scan_can_ids(can, DIAGNOSTIC_CAN_IDS)
    if not result:
        print("\nRLM not found. Check wiring and try manual CAN ID with --can-id")
        return
    tx_id, rx_id, extended = result

    isotp = ISOTP(can, tx_id, rx_id, extended=extended)
    uds = UDSClient(isotp, verbose=True)

    # Step 2: Read basic info (no security needed)
    print("\n=== READING BASIC ECU INFO ===")
    basic_dids = [0xF190, 0xF188, 0xF113, 0xF18C, 0xD100, 0x3B51, 0x3B08]
    for did in basic_dids:
        uds.read_data_by_identifier(did)
        time.sleep(0.05)

    # Step 3: Enter extended session
    print("\n=== ENTERING EXTENDED SESSION ===")
    if not uds.diagnostic_session_control(SESSION_EXTENDED):
        print("Could not enter extended session. Scanning with default session...")

    # Step 4: Unlock security
    print("\n=== SECURITY UNLOCK ===")
    uds.security_access_with_keybag(1)

    # Step 5: Scan DID ranges
    print("\n=== SCANNING DID RANGES ===")
    did_ranges = [
        ("3Bxx (suspension status)", list(range(0x3B00, 0x3B80))),
        ("D1xx (ECU operating data)", list(range(0xD100, 0xD140))),
        ("F1xx (Ford engineering DIDs)", list(range(0xF100, 0xF140))),
        ("E4xx (calibration data)", list(range(0xE440, 0xE500))),
        ("D9xx (extended data)", list(range(0xD900, 0xD940))),
        ("02xx-05xx (service data)", list(range(0x0200, 0x0240))),
    ]

    all_found = []
    for name, dids in did_ranges:
        print(f"\n--- {name} ---")
        found = scan_dids(uds, dids)
        all_found.extend(found)

    # Summary
    print("\n" + "=" * 60)
    print(f"SUMMARY: {len(all_found)} readable DIDs found")
    print("=" * 60)
    print(f"{'DID':>8} {'Size':>6}  Data (hex)")
    print("-" * 40)
    for did, data in sorted(all_found):
        hex_str = " ".join(f"{b:02X}" for b in data[:16])
        if len(data) > 16:
            hex_str += " ..."
        print(f"  0x{did:04X}  {len(data):>4}B  {hex_str}")


def interactive_shell(uds: UDSClient):
    """Interactive UDS command shell."""
    print("\n" + "=" * 60)
    print("UDS INTERACTIVE SHELL")
    print("Commands: tp, session <type>, seed <level>, key <hex>, read <did>,")
    print("          ioctl <id> <ctrl_byte> [data], quit")
    print("=" * 60)

    while True:
        try:
            cmd = input("\nuds> ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not cmd:
            continue

        parts = cmd.split()
        op = parts[0].lower()

        if op == "quit" or op == "exit":
            break
        elif op == "tp":
            uds.tester_present()
        elif op == "session":
            session_map = {"default": 0x01, "prog": 0x02, "extended": 0x03}
            stype = parts[1].lower() if len(parts) > 1 else "extended"
            stype_int = session_map.get(stype, int(stype, 16))
            uds.diagnostic_session_control(stype_int)
        elif op == "seed":
            level = int(parts[1]) if len(parts) > 1 else 1
            result = uds.security_access_request_seed(level)
            if result:
                level, seed = result
                print(f"  Seed: {' '.join(f'{b:02X}' for b in seed)}")
                # Try keybag
                candidates = try_ford_keybag(seed[:3])
                print(f"  From keybag ({len(candidates)} keys):")
                for key_str, computed in candidates[:5]:
                    print(f"    '{key_str}' -> {computed.hex()}")
                if len(candidates) > 5:
                    print(f"    ... and {len(candidates) - 5} more")
        elif op == "unlock":
            level = int(parts[1]) if len(parts) > 1 else 1
            uds.security_access_with_keybag(level)
        elif op == "key":
            level = int(parts[1]) if len(parts) > 1 else 1
            key_hex = parts[2] if len(parts) > 2 else ""
            key = bytes.fromhex(key_hex.replace(" ", ""))
            uds.security_access_send_key(level, key)
        elif op == "read":
            did = int(parts[1], 16) if len(parts) > 1 else 0xF190
            uds.read_data_by_identifier(did)
        elif op == "ioctl":
            cid = int(parts[1], 16) if len(parts) > 1 else 0x0200
            cb = int(parts[2], 16) if len(parts) > 2 else 0x03
            data_str = parts[3] if len(parts) > 3 else ""
            data = bytes.fromhex(data_str.replace(" ", "")) if data_str else b""
            result = uds.io_control_by_id(cid, cb, data)
            if result:
                print(f"  Result: {' '.join(f'{b:02X}' for b in result)}")
        else:
            print(f"Unknown command: {op}")


# ============================================================================
# Main
# ============================================================================


def main():
    parser = argparse.ArgumentParser(
        description="UDS-over-CAN tool for Discovery 3 RLM"
    )
    parser.add_argument("--port", default="COM23", help="LilyGO serial port")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--tx-pin", type=int, default=27)
    parser.add_argument("--rx-pin", type=int, default=26)
    parser.add_argument("--speed", type=int, default=500)

    # Modes
    parser.add_argument(
        "--scan", action="store_true", help="Scan for RLM diagnostic CAN ID"
    )
    parser.add_argument(
        "--scan-all",
        action="store_true",
        help="Auto-discover RLM, unlock, and scan ALL DIDs",
    )
    parser.add_argument(
        "--can-id", type=str, help="Use specific TX CAN ID (hex, e.g. 0x740)"
    )
    parser.add_argument("--rx-id", type=str, help="Use specific RX CAN ID (hex)")
    parser.add_argument(
        "--11bit",
        dest="use_11bit",
        action="store_true",
        help="Use 11-bit CAN IDs",
    )
    parser.add_argument("--session", choices=["default", "prog", "extended"])
    parser.add_argument("--read-did", type=str, help="Read a DID (hex, e.g. F190)")
    parser.add_argument("--shell", action="store_true", help="Interactive UDS shell")
    parser.add_argument("--verbose", "-v", action="store_true", default=True)

    args = parser.parse_args()

    # Connect
    can = LilyGOCAN(
        port=args.port,
        baud=args.baud,
        tx_pin=args.tx_pin,
        rx_pin=args.rx_pin,
        speed=args.speed,
    )

    if not can.connect():
        return 1

    try:
        # Determine CAN IDs
        if args.can_id:
            tx_id = int(args.can_id, 16)
            rx_id = int(args.rx_id, 16) if args.rx_id else tx_id + 8
            extended = not args.use_11bit  # Default to 29-bit for manual CAN IDs
            isotp = ISOTP(can, tx_id, rx_id, extended=extended)
            uds = UDSClient(isotp, verbose=args.verbose)
        elif args.scan:
            result = scan_can_ids(can, DIAGNOSTIC_CAN_IDS)
            if not result:
                print("\nRLM not found. Try specifying CAN ID manually with --can-id")
                return 1
            tx_id, rx_id, extended = result
            isotp = ISOTP(can, tx_id, rx_id, extended=extended)
            uds = UDSClient(isotp, verbose=args.verbose)
        else:
            # Default to 11-bit 0x740/0x748
            tx_id = 0x740
            rx_id = 0x748
            isotp = ISOTP(can, tx_id, rx_id, extended=False)
            uds = UDSClient(isotp, verbose=args.verbose)

        # Execute requested action
        if args.scan:
            pass  # Already scanned above

        if args.scan_all:
            auto_discover_and_scan(can)
            return 0

        if args.session:
            session_map = {"default": 0x01, "prog": 0x02, "extended": 0x03}
            uds.diagnostic_session_control(session_map[args.session])

        if args.read_did:
            did = int(args.read_did, 16)
            uds.read_data_by_identifier(did)

        if args.shell:
            interactive_shell(uds)

        # If no specific action, just test connectivity
        if not any([args.scan, args.session, args.read_did, args.shell]):
            print("\nTesting connectivity (TesterPresent on default CAN ID)...")
            if uds.tester_present():
                print("Communication established!")
            else:
                print("No response. Try --scan to find correct CAN ID.")

    finally:
        can.disconnect()

    return 0


if __name__ == "__main__":
    sys.exit(main())
