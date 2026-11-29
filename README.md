# Nightstand for Home Assistant

A Home Assistant integration for
[Nightstand](https://github.com/LTimothy/nightstand), local control of
Eight Sleep Pods. Forked from
[hass-free-sleep](https://github.com/Mrtenz/hass-free-sleep) by Maarten
Zuidhoorn.

Not affiliated with, endorsed by, or supported by Eight Sleep, Inc.

## Requirements

- Nightstand 3.12.0 or newer
- Home Assistant 2025.11 or newer

## Install

On Home Assistant 2026.11 or newer:

1. Under Settings > Marketplace, select Add from link and enter
   `https://github.com/LTimothy/hass-nightstand`. Custom repositories need
   the GitHub connection.
2. Select Install, then enter the Pod's address with its port, for example
   `http://10.0.0.5:3000`.

On Home Assistant 2025.11 to 2026.10, with HACS:

1. In HACS, open the menu, choose Custom repositories, and add
   `https://github.com/LTimothy/hass-nightstand` with the type Integration.
2. Download Nightstand and restart Home Assistant.
3. Under Settings > Devices & services, add Nightstand and enter the Pod's
   address with its port.

## Entities

The Pod: Priming, Water level, Room temperature, LED brightness, Prime
daily, Prime daily time, Restart before priming, Prime now, Restart and
Software update.

Each side: a climate entity for temperature and power, Away mode, Pause
schedule, Presence, Bed temperature, Heart rate, Breathing rate, Sleep
score, Got into bed and Got out of bed (off by default), Next alarm, Missed
alarm, Alarm ringing, Stop alarm, Snooze alarm, One-time alarm, One-time
alarm time, Taps and Cover buttons.

## Notes

- Presence, heart rate, breathing rate and the temperatures need Biometrics
  turned on in Nightstand, and show as unknown after 5 minutes without a
  report, or 10 for heart rate and breathing rate.
- Taps fires `double_tap`, `triple_tap` or `quad_tap`. Cover buttons fires
  `plus`, `minus` or `center`. A Pod 5 hub with a Pod 5 cover has no tap
  zones, so it has no Taps entity and its plus and minus arrive as Cover
  buttons.
- Pause schedule pauses tonight only. One-time alarm rings at the next time
  the clock reads One-time alarm time, in the Pod's time zone.
- Setting a temperature counts as a change by hand, as in the Nightstand
  app. Turning a side on or off does not.
- Software update reads Nightstand's release list from GitHub. Install
  updates from the Nightstand app.
- Pod status and presence are pushed as they change, and everything is also
  polled every 30 seconds.
- Nightstand has no login. Keep the Pod on a trusted network.

## Credits

Forked from [hass-free-sleep](https://github.com/Mrtenz/hass-free-sleep) by
[Maarten Zuidhoorn](https://github.com/Mrtenz). Most of the code here is
his.

## License

MIT. See [LICENSE](LICENSE).
