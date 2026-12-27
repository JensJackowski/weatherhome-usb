# FT0203A USB observations

These notes describe the tested console. Field interpretations are empirical.

Open the Linux hidraw node read/write. Send 65 bytes consisting of report ID 00, request 03 04 07 and 61 zero bytes. Read two 64-byte reports and concatenate them. Keep the first 78 bytes. The rest can contain stale data. Byte 0 is length 0x4e, byte 1 is command 04 and byte 77 equals the sum of bytes 0 through 76 modulo 256.

Offsets start at zero. Multi-byte integers are little-endian.

| Offset | Interpretation |
|---|---|
| 7, 10, 30, 42 | Indoor, outdoor, dew point, feels-like. Take low 12 bits of each word, subtract 720 and divide by 18 for °C |
| 9, 22 | Indoor and outdoor relative humidity in percent |
| 54, 56 | Absolute and relative pressure in tenths of hPa |
| 58–60 | Two packed 12-bit values, wind speed then gust in tenths of m/s. Multiply by 0.36 for km/h |
| 61 | Low 12 bits of word, direction in degrees |
| 63, 65 | Two 16-bit rain counters in tenths of mm, interpreted as 1 h and 24 h |
| 72–74 | Low 20 bits, presumed cumulative rain in tenths of mm |

The driver checks bit 6 of byte 4 for rain availability. The water test confirmed counter changes. Both short-period counters matched during that test, so their exact windows need independent confirmation. The driver sends no reset or configuration commands.
