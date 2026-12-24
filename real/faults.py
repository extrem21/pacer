"""Slows one container down by tightening its cgroup limits from outside."""

import subprocess
from enum import Enum
from pathlib import Path

COMPOSE = ["docker", "compose", "-f", str(Path(__file__).parent / "compose.yaml")]


class Fault(Enum):
    CPU = "cpu"  # a lower share of a core, like a processor that overheats
    DISK = "disk"  # a cap on write speed, like a failing drive


CPU_NORMAL = "5000 10000"  # microseconds of CPU allowed per 10 ms
CPU_SLOW = "4000 10000"  # the same work now takes 5000 / 4000 = 1.25 times as long
DISK_SLOW = 1_500_000  # bytes per second; measured to make jobs roughly 1.25 times as long


def _in_injector(script: str, *args: str) -> str:
    command = [*COMPOSE, "exec", "-T", "injector", "sh", "-ec", script, "sh", *args]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


_FIND = 'd=$(find /sys/fs/cgroup -type d -name "*$1*" | head -1); test -n "$d"; '


def disk_of(name: str) -> str:
    """The device number the container writes to, such as 253:0."""
    # Virtual devices can appear in the list too. The one with most writes is the disk.
    lines = _in_injector(_FIND + 'cat "$d/io.stat"', name).splitlines()
    written = {
        line.split()[0]: int(dict(p.split("=") for p in line.split()[1:]).get("wbytes", 0))
        for line in lines
        if "wbytes=" in line
    }
    return max(written, key=lambda device: written[device])


def write_limit(name: str, file: str, value: str) -> None:
    _in_injector(_FIND + 'echo "$3" > "$d/$2"', name, file, value)


def inject(fault: Fault, name: str, disk: str) -> None:
    if fault is Fault.CPU:
        write_limit(name, "cpu.max", CPU_SLOW)
    else:
        write_limit(name, "io.max", f"{disk} wbps={DISK_SLOW}")


def heal(name: str, disk: str) -> None:
    write_limit(name, "cpu.max", CPU_NORMAL)
    write_limit(name, "io.max", f"{disk} wbps=max")
