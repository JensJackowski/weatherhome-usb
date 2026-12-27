"""Small Linux USB-HID driver for the FT0203A. No external dependencies."""

import argparse
import fcntl
import json
import os
import re
import select
import struct
from pathlib import Path

USB_ID = (0x1130, 0x0829)


def decode(b: bytes):
    """Return readings (metric, wind in km/h) and packed wind/rain counters."""

    if len(b) < 78 or b[:2] != bytes([78, 4]) or sum(b[:77]) % 256 != b[77]:
        raise ValueError("Invalid length, command or checksum")

    def word(i):
        return int.from_bytes(b[i : i + 2], "little")

    def temp(i):
        v = word(i) & 4095
        return round((v - 720) / 18, 1) if v < 2042 else None

    def pressure(i):
        return word(i) / 10 if 3000 <= word(i) <= 12000 else None

    def humidity(i):
        return b[i] if b[i] <= 100 else None

    direction = word(61) & 4095
    values = {
        "out": temp(10),
        "rh": humidity(22),
        "dew": temp(30),
        "feel": temp(42),
        "indoor": temp(7),
        "irh": humidity(9),
        "rel": pressure(56),
        "abs": pressure(54),
        "dir": direction if direction <= 360 else None,
    }
    raw = [
        word(58) & 4095,
        word(59) >> 4,
        word(63),
        word(65),
        int.from_bytes(b[67:70], "little") & 1048575,
        int.from_bytes(b[69:72], "little") >> 4,
        int.from_bytes(b[72:75], "little") & 1048575,
    ]
    for k, n in zip(("wind", "gust"), raw[:2]):
        values[k] = round(n * 0.36, 2) if n < 2042 else None
    if b[4] & 64:
        for k, n in zip(("rain1", "rain24"), raw[2:4]):
            values[k] = n / 10 if n < 65530 else None
    values.setdefault("rain1", None)
    values.setdefault("rain24", None)
    return values, raw


def discover():
    found = []
    for p in Path("/sys/class/hidraw").glob("hidraw*"):
        try:
            if (
                "HID_ID=0003:00001130:00000829"
                in (p / "device/uevent").read_text().upper()
            ):
                found.append("/dev/" + p.name)
        except OSError:
            continue
    if len(found) != 1:
        raise OSError(
            "Expected one FT0203A USB candidate, found "
            + str(found)
            + ". Check USB or specify --device."
        )
    return found[0]


def read_usb(device=None):
    """Read current observations only. Never send settings or reset commands."""
    path = device or discover()
    if not re.fullmatch(r"/dev/hidraw[0-9]+", path):
        raise ValueError("Expected /dev/hidrawN")
    fd = os.open(path, os.O_RDWR | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        # HIDIOCGRAWINFO on x86_64 and aarch64 Linux
        if struct.unpack("IHH", fcntl.ioctl(fd, 0x80084803, bytes(8))) != (3, *USB_ID):
            raise ValueError("Wrong USB device")
        # Report ID 0, three-byte request, zero padding.
        if os.write(fd, bytes([0, 3, 4, 7]) + bytes(61)) != 65:
            raise OSError("Incomplete HID write")
        buf = b""
        for _ in range(2):
            if not select.select([fd], [], [], 3)[0]:
                raise TimeoutError("USB timeout")
            chunk = os.read(fd, 64)
            if len(chunk) != 64:
                raise OSError("Short HID read")
            buf += chunk
        return decode(buf)
    finally:
        os.close(fd)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--device", help="Override automatic selection, e.g. /dev/hidraw1"
    )
    try:
        print(json.dumps(read_usb(parser.parse_args().device)[0], indent=2))
    except (OSError, ValueError) as err:
        parser.exit(1, str(err) + "\n")
