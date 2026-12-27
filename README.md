# WeatherHome USB • Cotech FT0203A for Home Assistant and Linux

**Sold in Sweden by Clas Ohlson** as [Trådlös väderstation med USB](https://www.clasohlson.com/se/Tradlos-vaderstation-med-USB/p/36-9231), article **36-9231**. The [manual](https://www.clasohlson.com/medias/sys_master/h3f/h5b/68315131641886.pdf#page=1) calls it *Wireless Weather Station with USB*, model **FT0203A**.

[Svenska](README.sv.md) · [Home Assistant setup](weatherhome/DOCS.md) · [USB protocol](PROTOCOL.md)

Plug the indoor display into a Linux host over USB. The outdoor unit continues to send readings to the display by radio. A small Python driver requests current observations directly from the display. Local operation requires no vendor software or cloud account.

## Home Assistant OS

1. Set up the Mosquitto broker app and MQTT integration with discovery enabled.
2. In the app store, open Repositories and add the GitHub URL of this repository. Install **WeatherHome USB**. This is a Supervisor app, separate from HACS.
3. Check that the display is mapped to `/dev/hidraw0` and set your time zone. [See setup](weatherhome/DOCS.md) for other device paths.
4. Start the app. Look for **WeatherHome** under MQTT.

The app polls every 10 seconds. It supplies 13 sensors covering indoor and outdoor temperature and humidity, dew point, feels-like temperature, absolute and relative pressure, wind direction, speed and gust, plus two rain counters. Weather Underground and Weathercloud uploads are optional and off by default. Indoor observations stay on the local MQTT broker.

## Try it on Linux

With Python 3.10+ and read/write permission on the correct hidraw device, run from the repository root. Stop other programs polling the station first.

```sh
python3 weatherhome/weatherhome.py
```

This prints one JSON observation. If multiple devices match, specify e.g. `--device /dev/hidraw1`. Verify the hardware first. The observed USB signature is **1130:0829 TENX TMU313X USB R/W64**. Other hardware may share that identifier.

## Status and scope

Experimental 0.1.0. Based on a working FT0203A installation. The public version has been tested with recorded USB responses and a local MQTT broker. A live test of this release on Home Assistant OS and both upload services is pending. Other brands and models remain unverified. Please report model numbers and observations without keys or identifying data.

This app creates its own MQTT entities. It does not migrate existing installations, edit dashboards, modify automations or remove other integrations. One station per broker. No historical data import or display clock adjustment.

## Run offline tests

In a virtual environment from the repository root, run

```sh
python -m pip install paho-mqtt==2.1.0
cd weatherhome
python -m unittest discover -s tests -v
```

Independent community project. See [LICENSE](LICENSE). For background see the [Home Assistant community discussion](https://community.home-assistant.io/t/cotech-usb-weather-station-with-home-assistant-possible/340294).
