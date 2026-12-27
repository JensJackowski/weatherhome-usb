"""Optional station uploads. Only allow-listed outdoor observations are sent."""

import http.client
import json
import math
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode


def daily_total(v, raw, now, path=Path("/data/cloud-rain.json")):
    # FT0203A total counter in 0.1 mm. No baseline => no daily report.
    if v.get("rain24") is None or not 0 <= raw[6] < 0xFFFFA:
        return None
    day = now.date().isoformat()
    n = raw[6]
    data = json.loads(path.read_text()) if path.exists() else {}
    new = dict(data)
    if now.hour == 23 and now.minute == 59 and now.second >= 30:
        new["next"] = [(now.date() + timedelta(days=1)).isoformat(), n]
    if new.get("next", [None])[0] == day:
        new["base"] = new.pop("next")
        new["last"] = new["base"][1]
    result = None
    if new.get("base", [None])[0] == day:
        if n < new["last"]:
            new.pop("base")
        else:
            new["last"] = n
            result = (n - new["base"][1]) / 10
    if data != new:
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(new))
        temp.replace(path)
    return result


def parameters(service, v, total):
    def valid(k, lo, hi):
        val = v.get(k)
        return isinstance(val, (float, int)) and math.isfinite(val) and lo <= val <= hi

    if not valid("out", -40, 60) or not valid("rh", 0, 100):
        return {}
    if service == "wu":
        p = {
            "action": "updateraw",
            "dateutc": "now",
            "softwaretype": "WeatherHome-USB-0.1",
            "tempf": round(v["out"] * 1.8 + 32, 2),
            "humidity": round(v["rh"]),
        }
        if valid("dew", -80, 60):
            p["dewptf"] = round(v["dew"] * 1.8 + 32, 2)
        if valid("rel", 900, 1100):
            p["baromin"] = round(v["rel"] / 33.8638866667, 4)
        if valid("dir", 0, 360):
            p["winddir"] = int(v["dir"]) % 360
        for k, name in [("wind", "windspeedmph"), ("gust", "windgustmph")]:
            if valid(k, 0, 216):
                p[name] = round(v[k] / 1.609344, 2)
        if valid("rain1", 0, 500):
            p["rainin"] = round(v["rain1"] / 25.4, 4)
        if total is not None and 0 <= total <= 1000:
            p["dailyrainin"] = round(total / 25.4, 4)
    else:
        p = {"temp": round(v["out"] * 10), "hum": round(v["rh"])}
        if valid("dew", -40, 60):
            p["dew"] = round(v["dew"] * 10)
        if valid("rel", 900, 1100):
            p["bar"] = round(v["rel"] * 10)
        if valid("dir", 0, 360):
            p["wdir"] = int(v["dir"]) % 360
        if valid("wind", 0, 216):
            p["wspd"] = round(v["wind"] / 0.36)
        if valid("gust", 0, 216):
            p["wspdhi"] = round(v["gust"] / 0.36)
        if total is not None and 0 <= total <= 1000:
            p["rain"] = round(total * 10)
    return p


def send(service, station, key, params):
    if service == "wu":
        host = "weatherstation.wunderground.com"
        route = "/weatherstation/updateweatherstation.php"
        auth = {"ID": station, "PASSWORD": key}
    else:
        host = "api.weathercloud.net"
        route = "/v01/set"
        auth = {"wid": station, "key": key}
    # HTTPS only. Never log path, payload, response text or credentials.
    conn = http.client.HTTPSConnection(host, timeout=12)
    try:
        conn.request(
            "GET",
            route + "?" + urlencode({**auth, **params}),
            headers={"User-Agent": "WeatherHome-USB/0.1.0", "Connection": "close"},
        )
        res = conn.getresponse()
        body = res.read(2048).strip().lower()
        if res.status != 200:
            return res.status
        if service == "wu" and body.startswith(b"success"):
            return 200
        if service == "wc" and body in (b"200", b"400", b"401", b"429", b"500"):
            return int(body)
        if b"invalidpasswordid" in body:
            return 401
        return 0
    finally:
        conn.close()


class Cloud:
    def __init__(self, cfg, zone):
        self.zone = zone
        self.targets = {}
        try:
            for svc, label, interval in [
                ("wu", "Weather Underground", 300),
                ("wc", "Weathercloud", 610),
            ]:
                if not cfg.get(svc + "_enabled", False):
                    continue
                station = (cfg.get(svc + "_id") or "").strip()
                key = (cfg.get(svc + "_key") or "").strip()
                if not station or not key:
                    print(label, "– Missing ID or key")
                    continue
                self.targets[svc] = {
                    "label": label,
                    "interval": interval,
                    "station": station,
                    "key": key,
                    "due": 0,
                    "busy": False,
                }
        except Exception:
            print("Invalid upload settings.")
        if not self.targets:
            print("Cloud uploads disabled.")

    def worker(self, svc, t, p):
        try:
            code = send(svc, t["station"], t["key"], p)
            msg = {
                200: "OK",
                400: "Rejected",
                401: "Check station ID/key. Retry in 1 hour",
                429: "Rate limited",
                0: "Unexpected reply",
            }
            print(
                t["label"],
                msg.get(code, "HTTP " + str(code)),
                time.strftime("%H:%M UTC", time.gmtime()),
            )
            if code == 401:
                t["due"] = time.monotonic() + 3600
            if code == 429:
                t["due"] = time.monotonic() + max(900, t["interval"])
        except Exception as e:
            print(t["label"], "HTTPS error", type(e).__name__)
        finally:
            t["busy"] = False

    def tick(self, v, raw):
        if not self.targets:
            return
        try:
            total = daily_total(v, raw, datetime.now(self.zone))
        except Exception:
            total = None
            if not getattr(self, "warned", False):
                print("Daily rain unavailable. Check /data/cloud-rain.json")
            self.warned = True
        for svc, t in self.targets.items():
            if t["busy"] or time.monotonic() < t["due"]:
                continue
            p = parameters(svc, v, total)
            if not p:
                continue
            t["due"] = time.monotonic() + t["interval"]
            t["busy"] = True
            threading.Thread(target=self.worker, args=(svc, t, p), daemon=True).start()
