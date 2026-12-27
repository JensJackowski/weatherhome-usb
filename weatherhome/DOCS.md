# WeatherHome USB setup

Use one FT0203A display with one app instance. Stop any previous USB reader before starting. Do not run this alongside an older local version.

## USB access

In Home Assistant hardware information, find USB 1130:0829 and check its hidraw child. The default app maps only /dev/hidraw0. If the number differs, change the devices entry and the device option in config.yaml in your fork before installing it. A runtime option alone cannot grant access. Recheck the mapping after changing USB devices. The app checks the USB ID before writing a query.

## MQTT

Use the Supervisor-provided MQTT service with discovery prefix homeassistant. Configuration messages are retained. Sensor states are sent live under weatherhome_ft0203a/ and expire after 90 seconds of silence. A USB failure sets availability offline. A valid USB response alone does not prove that the outdoor transmitter is still updating.

To remove discovered entities, stop the app and clear its 13 retained discovery messages by publishing an empty retained payload to each exact homeassistant/sensor/weatherhome_ft0203a/KEY/config topic. The keys are listed in bridge.py under FIELDS.

## Optional sharing

Set timezone to an IANA zone such as Europe/Stockholm before enabling uploads. The default is UTC. Configure only the services you want, save and restart the app.

| Service | Enable | ID | Secret | Normal interval |
|---|---|---|---|---|
| Weather Underground | wu_enabled | wu_id (station ID) | wu_key (station key from My Devices, distinct from the API key) | 300 s |
| Weathercloud | wc_enabled | wc_id (Weathercloud ID) | wc_key (device key) | 610 s |

Each enabled service receives your station credentials and available outdoor observations over HTTPS, including relative pressure. Station data may be public. Keep keys out of screenshots and issue reports. Check app logs for acknowledgement and compare readings with your station page.

Daily rain uses the difference from a cumulative reading taken during the final 30 seconds before local midnight. Missing that window or detecting a counter reset suppresses the daily upload until another baseline is recorded. A rolling 24-hour sum can differ from a calendar day. Check rain periods against your display before relying on them.
