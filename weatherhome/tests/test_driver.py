import struct
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import weatherhome as wh
from bridge import FIELDS, discovery, publish
from uploads import Cloud, daily_total, parameters

DRY = (
    bytes.fromhex("""
4e 04 01 01 7f 00 00 2d 04 30 7b a3 7f fa a7 7f fa a7 7f fa a7 7f
54 7a 7a 7a 7a 7a 7a 7a 4c a3 7f fa a7 7f fa a7 7f fa a7 7f
7b a3 7f fa a7 7f fa a7 7f fa a7 7f 15 27 91 27 01 30 00 07 01 00
""")
    + bytes(13)
    + bytes([211])
)
WET = bytes.fromhex("""
4e 04 01 01 7f 00 00 31 04 30 a8 a3 7f fa a7 7f fa a7 7f fa a7 7f
50 7a 7a 7a 7a 7a 7a 7a 6d a3 7f fa a7 7f fa a7 7f fa a7 7f
a8 a3 7f fa a7 7f fa a7 7f fa a7 7f 11 27 8d 27 13 50 03 f1 00 2a
00 2a 00 2a 00 a0 02 00 2a 00 a0 02 00 50
""")


class TestWeather(unittest.TestCase):
    def test_dry(self):
        v, _ = wh.decode(DRY)
        self.assertEqual(
            [v[k] for k in ("out", "rh", "dew", "indoor", "rel", "dir", "rain1")],
            [9.5, 84, 6.9, 19.4, 1012.9, 263, 0],
        )

    def test_wet(self):
        v, _ = wh.decode(WET)
        self.assertEqual(
            v,
            {
                "out": 12,
                "rh": 80,
                "dew": 8.7,
                "feel": 12,
                "indoor": 19.6,
                "irh": 48,
                "rel": 1012.5,
                "abs": 1000.1,
                "dir": 241,
                "wind": 6.84,
                "gust": 19.08,
                "rain1": 4.2,
                "rain24": 4.2,
            },
        )

    def test_invalid(self):
        for frame in [DRY[:64], DRY[:-1] + bytes([0]), bytes([77, 5]) + DRY[2:]]:
            with self.assertRaises(ValueError):
                wh.decode(frame)

    def test_hid(self):
        with (
            patch.object(wh, "os") as io,
            patch("fcntl.ioctl") as info,
            patch("select.select", return_value=([7], [], [])),
        ):
            io.open.return_value = 7
            info.return_value = bytes(8)
            with self.assertRaises(ValueError):
                wh.read_usb("/dev/hidraw0")
            io.write.assert_not_called()
            info.return_value = struct.pack("IHH", 3, *wh.USB_ID)
            io.write.return_value = 65
            io.read.side_effect = [WET[:64], WET[64:] + bytes(50)]
            self.assertEqual(wh.read_usb("/dev/hidraw0"), wh.decode(WET))
            io.write.assert_called_once_with(7, bytes([0, 3, 4, 7]) + bytes(61))

    def test_mqtt(self):
        c = Mock()
        v, _ = wh.decode(WET)
        publish(c, v)
        self.assertEqual(set(v), set(FIELDS))
        for k in v:
            c.publish.assert_any_call(discovery(k)["state_topic"], str(v[k]))

    def test_cloud(self):
        v, _ = wh.decode(WET)
        self.assertEqual(parameters("wu", v, None)["tempf"], 53.6)
        self.assertEqual(parameters("wc", v, None)["wspd"], 19)
        for service in ("wu", "wc"):
            p = parameters(service, v, None)
            self.assertEqual(p, parameters(service, dict(v, indoor=33, irh=1), None))
            self.assertEqual(parameters(service, dict(v, out=None), None), {})
        self.assertFalse(Cloud({}, None).targets)
        self.assertEqual(
            Cloud(
                {"wu_enabled": True, "wu_id": "\tTEST ", "wu_key": "example"}, None
            ).targets["wu"]["station"],
            "TEST",
        )

    def test_rain(self):
        v, raw = wh.decode(WET)
        with TemporaryDirectory() as d:
            path = Path(d) / "test.json"
            self.assertIsNone(
                daily_total(v, raw, datetime(2026, 1, 1, 23, 59, 55), path)
            )
            raw[6] += 5
            now = datetime(2026, 1, 2)
            self.assertEqual(daily_total(v, raw, now, path), 0.5)
            raw[6] = 0
            self.assertIsNone(daily_total(v, raw, now, path))
