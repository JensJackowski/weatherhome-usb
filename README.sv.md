# Cotech FT0203A med USB i Home Assistant

Säljs i Sverige av Clas Ohlson som [Trådlös väderstation med USB](https://www.clasohlson.com/se/Tradlos-vaderstation-med-USB/p/36-9231), artikelnummer **36-9231**. Se [bruksanvisningen](https://www.clasohlson.com/medias/sys_master/h3f/h5b/68315131641886.pdf#page=31).

Anslut inomhusenheten med USB till datorn som kör Home Assistant OS. Utomhusgivaren skickar mätvärden trådlöst till displayen.

1. Installera Mosquitto broker och konfigurera MQTT med automatisk identifiering.
2. Lägg till GitHub-adressen till detta projekt i appbutiken under Datakällor (Repositories). Installera **WeatherHome USB**.
3. Kontrollera att displayen använder `/dev/hidraw0`. För andra sökvägar, se [installationsguiden](weatherhome/DOCS.md).
4. Ange `Europe/Stockholm` som tidszon i Sverige och starta appen.

Under MQTT visas 13 sensorer för temperatur, luftfuktighet, daggpunkt, upplevd temperatur, lufttryck, vind och nederbörd. Avläsning sker var tionde sekund. Överföring till Weather Underground och Weathercloud är frivillig och avstängd från början.

Version 0.1.0 är experimentell. Kontrollera regnvärdena mot displayen innan du använder dem för bevattning. [Mer om Linux och tester](README.md).
