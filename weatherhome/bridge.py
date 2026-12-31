"""Home Assistant app entry point."""

import json
import os
import time
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

import paho.mqtt.client as mqtt

from uploads import Cloud
from weatherhome import read_usb

ROOT = "weatherhome_ft0203a"
FIELDS = {
    "out": ("Outside temperature", "temperature", "°C"),
    "rh": ("Outside humidity", "humidity", "%"),
    "dew": ("Dew point", "temperature", "°C"),
    "feel": ("Feels like", "temperature", "°C"),
    "indoor": ("Indoor temperature", "temperature", "°C"),
    "irh": ("Indoor humidity", "humidity", "%"),
    "rel": ("Relative pressure", "atmospheric_pressure", "hPa"),
    "abs": ("Absolute pressure", "atmospheric_pressure", "hPa"),
    "dir": ("Wind direction", "wind_direction", "°"),
    "wind": ("Wind speed", "wind_speed", "km/h"),
    "gust": ("Wind gust", "wind_speed", "km/h"),
    "rain1": ("Rain 1 h", "precipitation", "mm"),
    "rain24": ("Rain 24 h", "precipitation", "mm"),
}


def discovery(k):
    name, kind, unit = FIELDS[k]
    doc = {
        "name": name,
        "unique_id": ROOT + "_" + k,
        "state_topic": ROOT + "/" + k,
        "availability_topic": ROOT + "/status",
        "expire_after": 90,
        "unit_of_measurement": unit,
        "device": {"identifiers": [ROOT], "name": "WeatherHome", "model": "FT0203A"},
    }
    if kind:
        doc["device_class"] = kind
    if not k.startswith("rain"):
        doc["state_class"] = "measurement"
    return doc


def connected(client, userdata, flags, reason, properties):
    if reason.is_failure:
        print("MQTT rejected connection")
        return
    for k in FIELDS:
        client.publish(
            f"homeassistant/sensor/{ROOT}/{k}/config",
            json.dumps(discovery(k)),
            qos=1,
            retain=True,
        )
    print("MQTT connected")


def connect():
    req = urllib.request.Request(
        "http://supervisor/services/mqtt",
        headers={"Authorization": "Bearer " + os.environ["SUPERVISOR_TOKEN"]},
    )
    with urllib.request.urlopen(req, timeout=5) as response:
        cfg = json.load(response)["data"]
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=ROOT)
    c.username_pw_set(cfg["username"], cfg["password"])
    if cfg.get("ssl"):
        c.tls_set()
    c.on_connect = connected
    c.will_set(ROOT + "/status", "offline", qos=1, retain=True)
    c.connect(cfg["host"], int(cfg["port"]), keepalive=30)
    c.loop_start()
    return c


def publish(client, values):
    for k in FIELDS:
        client.publish(ROOT + "/" + k, str(values.get(k)))
    client.publish(ROOT + "/status", "online", retain=True)


def main():
    options = json.loads(Path("/data/options.json").read_text())
    cloud = Cloud(options, ZoneInfo(options["timezone"]))
    client = None
    retry = 0
    while True:
        if client is None and time.monotonic() >= retry:
            try:
                client = connect()
            except Exception as exc:
                print("Check Supervisor MQTT service", type(exc).__name__)
                retry = time.monotonic() + 60
        try:
            values, raw = read_usb(options["device"])
        except (ValueError, OSError) as exc:
            print("USB read failed", exc)
            if client and client.is_connected():
                client.publish(ROOT + "/status", "offline", retain=True)
        else:
            if client and client.is_connected():
                publish(client, values)
            try:
                cloud.tick(values, raw)
            except Exception as exc:
                print("Upload skipped", type(exc).__name__)
        time.sleep(10)


if __name__ == "__main__":
    main()
