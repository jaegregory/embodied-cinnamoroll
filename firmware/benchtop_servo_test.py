"""Gate-02 Single-Axis Benchtop Test Harness for Feetech STS3032 & SCS0009 (via FE-URT-1).

Explicitly handles the Feetech protocol endianness split flagged in GATE-02 Q3:
- STS series (STS3032): LITTLE-ENDIAN 16-bit registers, 12-bit (0..4095) / 360 deg.
- SCS series (SCS0009): BIG-ENDIAN    16-bit registers, 10-bit (0..1023) / 300 deg.

Supports `--dry-run` mode to verify logging, C2 minimum-jerk trajectory generation,
and safety auto-abort logic BEFORE physical hardware arrives.

Tests (matching ADR-002 & GATE-02 §3):
  1. ping_and_info   - read present pos, voltage, temperature, load
  2. smooth_sweep    - C2 minimum-jerk sweep (no step inputs!) + tracking & sag CSV
  3. backlash_check  - bidirectional approach to 0 deg (hysteresis/deadband)
  4. thermal_hold    - constant-pose hold logging temp/V/load (auto-abort >=58°C or <=4.9V)

Usage:
  python benchtop_servo_test.py --dry-run --series sts3032 --test all
  python benchtop_servo_test.py --port COM5 --series sts3032 --id 1 --test smooth_sweep
  python benchtop_servo_test.py --port COM5 --series scs0009 --id 1 --test thermal_hold --minutes 15
"""

from __future__ import annotations

import argparse
import csv
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class ServoProfile:
    name: str
    endian: str          # "little" (STS) or "big" (SCS)
    resolution: int      # 4096 (STS) or 1024 (SCS)
    range_deg: float     # 360.0 (STS) or 300.0 (SCS)
    default_sweep_deg: tuple[float, float]
    max_rated_torque_nm: float
    safe_temp_c: float = 58.0
    min_voltage_v: float = 4.9

    def deg_to_raw(self, deg: float) -> int:
        center = self.resolution // 2
        raw = int(round(center + (deg / self.range_deg) * self.resolution))
        return max(0, min(self.resolution - 1, raw))

    def raw_to_deg(self, raw: int) -> float:
        center = self.resolution // 2
        return ((raw - center) / self.resolution) * self.range_deg


PROFILES = {
    "sts3032": ServoProfile("ST-3032-C001", "little", 4096, 360.0, (-40.0, 40.0), 0.147),
    "scs0009": ServoProfile("SCS0009", "big", 1024, 300.0, (-18.0, 35.0), 0.0735),
}


def min_jerk(s: float) -> float:
    s = max(0.0, min(1.0, s))
    return 10.0 * s**3 - 15.0 * s**4 + 6.0 * s**5


class FeetechBus:
    """Minimal half-duplex TTL protocol driver (Feetech 1.0 packet format: FF FF ID LEN INST ... CHK)."""

    # Common Feetech control table addresses (verify against supplier datasheet suffix!)
    ADDR_TORQUE_ENABLE = 0x28  # 40
    ADDR_GOAL_POS = 0x2A       # 42 (2 bytes)
    ADDR_PRESENT_POS = 0x38    # 56 (2 bytes)
    ADDR_PRESENT_SPEED = 0x3A  # 58 (2 bytes)
    ADDR_PRESENT_LOAD = 0x3C   # 60 (2 bytes)
    ADDR_PRESENT_VOLT = 0x3E   # 62 (1 byte, 0.1 V)
    ADDR_PRESENT_TEMP = 0x3F   # 63 (1 byte, °C)

    def __init__(self, port: str, baud: int, profile: ServoProfile, dry_run: bool = False) -> None:
        self.profile = profile
        self.dry_run = dry_run
        self._ser = None
        self._sim_pos_deg = 0.0
        self._sim_temp_c = 26.0
        self._sim_t0 = time.monotonic()

        if not dry_run:
            import serial  # type: ignore
            self._ser = serial.Serial(port=port, baudrate=baud, timeout=0.03)

    def close(self) -> None:
        if self._ser is not None:
            self._ser.close()

    @staticmethod
    def _checksum(body: list[int]) -> int:
        return (~sum(body)) & 0xFF

    def _encode_u16(self, val: int) -> list[int]:
        val = max(0, min(0xFFFF, int(val)))
        if self.profile.endian == "little":
            return [val & 0xFF, (val >> 8) & 0xFF]
        return [(val >> 8) & 0xFF, val & 0xFF]

    def _decode_u16(self, b0: int, b1: int) -> int:
        if self.profile.endian == "little":
            return b0 | (b1 << 8)
        return (b0 << 8) | b1

    def _write_bytes(self, servo_id: int, addr: int, data: list[int]) -> None:
        if self.dry_run:
            return
        body = [servo_id, len(data) + 3, 0x03, addr] + data  # INST_WRITE = 0x03
        pkt = bytes([0xFF, 0xFF] + body + [self._checksum(body)])
        self._ser.reset_input_buffer()
        self._ser.write(pkt)
        time.sleep(0.002)

    def _read_bytes(self, servo_id: int, addr: int, length: int) -> Optional[list[int]]:
        if self.dry_run:
            return None
        body = [servo_id, 4, 0x02, addr, length]  # INST_READ = 0x02
        pkt = bytes([0xFF, 0xFF] + body + [self._checksum(body)])
        self._ser.reset_input_buffer()
        self._ser.write(pkt)
        resp = self._ser.read(length + 6)
        if len(resp) < length + 6 or resp[0] != 0xFF or resp[1] != 0xFF:
            return None
        return list(resp[5 : 5 + length])

    def set_torque(self, servo_id: int, enable: bool) -> None:
        self._write_bytes(servo_id, self.ADDR_TORQUE_ENABLE, [1 if enable else 0])

    def write_goal_deg(self, servo_id: int, deg: float) -> None:
        if self.dry_run:
            # First-order lag approximation
            self._sim_pos_deg += 0.35 * (deg - self._sim_pos_deg)
            return
        raw = self.profile.deg_to_raw(deg)
        self._write_bytes(servo_id, self.ADDR_GOAL_POS, self._encode_u16(raw))

    def read_telemetry(self, servo_id: int) -> dict:
        if self.dry_run:
            elapsed = time.monotonic() - self._sim_t0
            self._sim_temp_c = 26.0 + 12.0 * (1.0 - math.exp(-elapsed / 180.0))
            return {
                "pos_deg": round(self._sim_pos_deg, 2),
                "load_pct": round(12.0 + 4.0 * math.sin(elapsed * 2.0), 1),
                "voltage_v": 5.88,
                "temp_c": round(self._sim_temp_c, 1),
            }
        buf = self._read_bytes(servo_id, self.ADDR_PRESENT_POS, 8)
        if not buf:
            raise TimeoutError(f"No telemetry response from servo ID {servo_id}")
        raw_pos = self._decode_u16(buf[0], buf[1])
        raw_load = self._decode_u16(buf[4], buf[5])
        load_mag = raw_load & 0x03FF
        load_sign = -1.0 if (raw_load & 0x0400) else 1.0
        return {
            "pos_deg": round(self.profile.raw_to_deg(raw_pos), 2),
            "load_pct": round(load_sign * (load_mag / 10.0), 1),
            "voltage_v": round(buf[6] * 0.1, 1),
            "temp_c": float(buf[7]),
        }


def check_safety(tm: dict, profile: ServoProfile) -> None:
    if tm["temp_c"] >= profile.safe_temp_c:
        raise RuntimeError(f"SAFETY ABORT: temp {tm['temp_c']}°C >= {profile.safe_temp_c}°C")
    if tm["voltage_v"] <= profile.min_voltage_v:
        raise RuntimeError(f"SAFETY ABORT: voltage {tm['voltage_v']}V <= {profile.min_voltage_v}V")


def run_smooth_sweep(bus: FeetechBus, servo_id: int, out_dir: Path, fast: bool = False) -> Path:
    lo, hi = bus.profile.default_sweep_deg
    csv_path = out_dir / f"{bus.profile.name}_id{servo_id}_smooth_sweep.csv"
    dt = 0.02 if not fast else 0.005
    seg_s = 1.2 if not fast else 0.25

    bus.set_torque(servo_id, True)
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "cmd_deg", "pos_deg", "err_deg", "load_pct", "voltage_v", "temp_c"])
        t_all = 0.0
        waypoints = [(0.0, hi), (hi, lo), (lo, 0.0)]
        for a, b in waypoints:
            steps = int(round(seg_s / dt))
            for k in range(steps):
                cmd = a + (b - a) * min_jerk(k / max(1, steps - 1))
                bus.write_goal_deg(servo_id, cmd)
                tm = bus.read_telemetry(servo_id)
                check_safety(tm, bus.profile)
                w.writerow([round(t_all, 3), round(cmd, 2), tm["pos_deg"], round(cmd - tm["pos_deg"], 2), tm["load_pct"], tm["voltage_v"], tm["temp_c"]])
                t_all += dt
                if not bus.dry_run:
                    time.sleep(dt)
    return csv_path


def run_backlash(bus: FeetechBus, servo_id: int) -> dict:
    bus.set_torque(servo_id, True)
    results = []
    for start in (20.0, -20.0):
        for k in range(25):
            bus.write_goal_deg(servo_id, start * (1.0 - min_jerk(k / 24.0)))
            if not bus.dry_run:
                time.sleep(0.02)
        tm = bus.read_telemetry(servo_id)
        results.append(tm["pos_deg"])
    return {"from_pos20_deg": results[0], "from_neg20_deg": results[1], "hysteresis_deg": round(abs(results[0] - results[1]), 2)}


def main() -> None:
    ap = argparse.ArgumentParser(description="Feetech STS3032/SCS0009 Gate-02 benchtop test harness")
    ap.add_argument("--series", choices=["sts3032", "scs0009"], required=True)
    ap.add_argument("--port", default="COM5")
    ap.add_argument("--baud", type=int, default=1_000_000)
    ap.add_argument("--id", type=int, default=1)
    ap.add_argument("--test", choices=["ping", "smooth_sweep", "backlash", "thermal_hold", "all"], default="all")
    ap.add_argument("--minutes", type=float, default=15.0)
    ap.add_argument("--dry-run", action="store_true", help="Simulate servo responses without hardware")
    args = ap.parse_args()

    profile = PROFILES[args.series]
    out_dir = Path(__file__).resolve().parent / "benchtop_logs"
    out_dir.mkdir(parents=True, exist_ok=True)
    bus = FeetechBus(args.port, args.baud, profile, dry_run=args.dry_run)

    try:
        print(f"=== {profile.name} (endian={profile.endian}, res={profile.resolution}, dry_run={args.dry_run}) ===")
        if args.test in ("ping", "all"):
            print("PING:", bus.read_telemetry(args.id))
        if args.test in ("smooth_sweep", "all"):
            p = run_smooth_sweep(bus, args.id, out_dir, fast=args.dry_run)
            print("SMOOTH_SWEEP_CSV:", p)
        if args.test in ("backlash", "all"):
            print("BACKLASH:", run_backlash(bus, args.id))
        if args.test == "thermal_hold":
            total_s = 5.0 if args.dry_run else args.minutes * 60.0
            bus.set_torque(args.id, True)
            bus.write_goal_deg(args.id, 0.0)
            csv_p = out_dir / f"{profile.name}_id{args.id}_thermal_hold.csv"
            with csv_p.open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["t_s", "pos_deg", "load_pct", "voltage_v", "temp_c"])
                for sec in range(int(total_s)):
                    tm = bus.read_telemetry(args.id)
                    check_safety(tm, profile)
                    w.writerow([sec, tm["pos_deg"], tm["load_pct"], tm["voltage_v"], tm["temp_c"]])
                    if not args.dry_run:
                        time.sleep(1.0)
            print("THERMAL_HOLD_CSV:", csv_p)
    finally:
        bus.set_torque(args.id, False)
        bus.close()
        print("TORQUE_DISABLED_SAFE_EXIT")


if __name__ == "__main__":
    main()
