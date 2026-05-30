#!/usr/bin/env python3
import argparse
import glob
import logging
import os
import signal
import time

import hid


VID = 0xAA88
PID = 0x8666
INTERVAL_SECONDS = 1.0


running = True


def clamp(value, low, high):
    try:
        value = int(round(float(value)))
    except (TypeError, ValueError):
        value = low
    return max(low, min(high, value))


def read_text(path):
    try:
        with open(path, "r", encoding="ascii") as f:
            return f.read().strip()
    except OSError:
        return None


def read_int(path):
    value = read_text(path)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


class HwmonChip:
    def __init__(self, path):
        self.path = path
        self.name = (read_text(os.path.join(path, "name")) or "").lower()

    def values(self, kind):
        for input_path in sorted(glob.glob(os.path.join(self.path, f"{kind}[0-9]*_input"))):
            prefix = input_path[:-len("_input")]
            value = read_int(input_path)
            if value is None:
                continue
            label = read_text(prefix + "_label") or ""
            yield {
                "chip": self.name,
                "kind": kind,
                "path": input_path,
                "label": label.lower(),
                "value": value,
            }


class LinuxSensors:
    def __init__(self):
        self._last_cpu_total = None
        self._last_cpu_idle = None

    def read(self):
        return {
            "cpu_temp": self.cpu_temp(),
            "gpu_temp": self.gpu_temp(),
            "cpu_percent": self.cpu_percent(),
            "mem_percent": self.mem_percent(),
            "board_temp": self.board_temp(),
            "gpu_percent": self.gpu_percent(),
            "case_fan": self.case_fan(),
            "cpu_fan": self.cpu_fan(),
        }

    def chips(self):
        return [HwmonChip(path) for path in sorted(glob.glob("/sys/class/hwmon/hwmon*"))]

    def first_temp(self, chip_hints=(), label_hints=()):
        chip_hints = tuple(h.lower() for h in chip_hints)
        label_hints = tuple(h.lower() for h in label_hints)
        fallback = None

        for chip in self.chips():
            if chip_hints and not any(hint in chip.name for hint in chip_hints):
                continue
            for sensor in chip.values("temp"):
                celsius = sensor["value"] / 1000.0
                if fallback is None:
                    fallback = celsius
                searchable = f"{sensor['chip']} {sensor['label']} {sensor['path']}"
                if not label_hints or any(hint in searchable for hint in label_hints):
                    return clamp(celsius, 0, 99)

        return clamp(fallback or 0, 0, 99)

    def first_fan(self, chip_hints=(), label_hints=()):
        chip_hints = tuple(h.lower() for h in chip_hints)
        label_hints = tuple(h.lower() for h in label_hints)
        fallback = None

        for chip in self.chips():
            if chip_hints and not any(hint in chip.name for hint in chip_hints):
                continue
            for sensor in chip.values("fan"):
                rpm = sensor["value"]
                if rpm <= 0:
                    continue
                if fallback is None:
                    fallback = rpm
                searchable = f"{sensor['chip']} {sensor['label']} {sensor['path']}"
                if not label_hints or any(hint in searchable for hint in label_hints):
                    return clamp(rpm, 0, 65535)

        return clamp(fallback or 0, 0, 65535)

    def cpu_temp(self):
        return self.first_temp(("k10temp", "zenpower"), ("tctl", "tdie", "package", "core"))

    def gpu_temp(self):
        return self.first_temp(("amdgpu",), ("edge", "junction", "gpu"))

    def board_temp(self):
        return self.first_temp(("nct", "acpi", "asus", "msi"), ("system", "motherboard", "mainboard", "systin"))

    def cpu_fan(self):
        return self.first_fan(("nct", "it", "asusec", "gigabyte"), ("cpu", "pump"))

    def case_fan(self):
        return self.first_fan(("nct", "it", "asusec", "gigabyte"), ("sys", "system", "chassis", "case")) or self.cpu_fan()

    def mem_percent(self):
        total = None
        available = None
        try:
            with open("/proc/meminfo", "r", encoding="ascii") as f:
                for line in f:
                    key, raw = line.split(":", 1)
                    if key == "MemTotal":
                        total = int(raw.split()[0])
                    elif key == "MemAvailable":
                        available = int(raw.split()[0])
        except OSError:
            return 0
        if not total or available is None:
            return 0
        return clamp((total - available) * 100 / total, 0, 100)

    def cpu_percent(self):
        try:
            with open("/proc/stat", "r", encoding="ascii") as f:
                fields = f.readline().split()[1:]
        except OSError:
            return 0
        values = [int(field) for field in fields]
        idle = values[3] + (values[4] if len(values) > 4 else 0)
        total = sum(values)
        if self._last_cpu_total is None:
            self._last_cpu_total = total
            self._last_cpu_idle = idle
            return 0
        total_delta = total - self._last_cpu_total
        idle_delta = idle - self._last_cpu_idle
        self._last_cpu_total = total
        self._last_cpu_idle = idle
        if total_delta <= 0:
            return 0
        return clamp((total_delta - idle_delta) * 100 / total_delta, 0, 100)

    def gpu_percent(self):
        for chip in self.chips():
            if "amdgpu" not in chip.name:
                continue
            value = read_int(os.path.join(chip.path, "device", "gpu_busy_percent"))
            if value is not None:
                return clamp(value, 0, 100)
        return 0


class SkadiDisplay:
    def __init__(self):
        self.device = None

    def connect(self):
        if self.device is not None:
            return
        device = hid.device()
        device.open(VID, PID)
        device.set_nonblocking(True)
        self.device = device
        logging.info("Connected to Skadi HID VID_%04X PID_%04X", VID, PID)

    def close(self):
        if self.device is not None:
            try:
                self.device.close()
            finally:
                self.device = None

    def write(self, stats):
        self.connect()
        case_fan = clamp(stats["case_fan"], 0, 65535)
        cpu_fan = clamp(stats["cpu_fan"], 0, 65535)
        payload = bytes([
            0,
            clamp(stats["cpu_temp"], 0, 99),
            clamp(stats["gpu_temp"], 0, 99),
            clamp(stats["cpu_percent"], 0, 100),
            clamp(stats["mem_percent"], 0, 100),
            clamp(stats["board_temp"], 0, 99),
            clamp(stats["gpu_percent"], 0, 100),
            (case_fan >> 8) & 0xFF,
            case_fan & 0xFF,
            (cpu_fan >> 8) & 0xFF,
            cpu_fan & 0xFF,
        ])
        self.device.write(payload)
        return payload


def handle_signal(_signum, _frame):
    global running
    running = False


def setup_logging(verbose):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(message)s")


def main():
    parser = argparse.ArgumentParser(description="Gamepower Skadi Round Linux display service")
    parser.add_argument("--once", action="store_true", help="send one update and exit")
    parser.add_argument("--fixed", type=int, help="send a fixed CPU temperature for testing")
    parser.add_argument("--interval", type=float, default=INTERVAL_SECONDS, help="update interval in seconds")
    parser.add_argument("--verbose", action="store_true", help="print debug logs")
    args = parser.parse_args()

    setup_logging(args.verbose)
    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    sensors = LinuxSensors()
    display = SkadiDisplay()

    try:
        while running:
            stats = sensors.read()
            if args.fixed is not None:
                stats["cpu_temp"] = clamp(args.fixed, 0, 99)
            payload = display.write(stats)
            logging.info(
                "CPU %sC GPU %sC CPU %s%% RAM %s%% MB %sC GPU %s%% Fan %s RPM CPUFan %s RPM payload=%s",
                payload[1],
                payload[2],
                payload[3],
                payload[4],
                payload[5],
                payload[6],
                (payload[7] << 8) | payload[8],
                (payload[9] << 8) | payload[10],
                payload.hex(),
            )
            if args.once:
                break
            time.sleep(max(args.interval, 0.2))
    except OSError:
        logging.exception("Skadi HID write failed")
        raise
    finally:
        display.close()


if __name__ == "__main__":
    main()
