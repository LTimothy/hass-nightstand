# Nightstand for Home Assistant

Control an Eight Sleep Pod from Home Assistant, for Pods running
[Nightstand](https://github.com/LTimothy/nightstand), which controls them
locally. Forked from
[hass-free-sleep](https://github.com/Mrtenz/hass-free-sleep) by Maarten
Zuidhoorn.

Not affiliated with, endorsed by, or supported by Eight Sleep, Inc.

## Requirements

- Nightstand 3.12.0 or newer
- Home Assistant 2025.11 or newer
- A trusted network for the Pod, because Nightstand has no login

## Install

On Home Assistant 2026.11 or newer:

1. Under Settings > Marketplace, search for Nightstand and open it.
2. Select Install, then enter the Pod's address with its port, for example
   `http://10.0.0.5:3000`.

On Home Assistant 2025.11 to 2026.10, with HACS:

1. In HACS, search for Nightstand and open it.
2. Select Download, then restart Home Assistant.
3. Under Settings > Devices & services, add Nightstand and enter the Pod's
   address with its port.

## Entities

Each side:

| For | Entities |
| --- | --- |
| Temperature and power | A climate entity, Bed temperature |
| Schedule | Away mode, Pause schedule |
| Alarms | Next alarm, Missed alarm, Alarm ringing, Stop alarm, Snooze alarm, One-time alarm, One-time alarm time |
| Sleep | Presence, Heart rate, Breathing rate, Sleep score, Got into bed and Got out of bed (off by default) |
| Cover | Taps, Cover buttons |

The Pod:

| For | Entities |
| --- | --- |
| Status | Water level, Room temperature, Priming |
| Priming | Prime now, Prime daily, Prime daily time, Restart before priming |
| Device | LED brightness, Restart, Software update |

## Notes

- **Biometrics:** Presence, Room temperature, Bed temperature, Heart rate and
  Breathing rate need it turned on in Nightstand.
- **Unknown readings:** those five show as unknown when the Pod's report is
  more than 5 minutes old. Heart rate and Breathing rate also show as unknown
  with no reading in the last 10 minutes, or 5 minutes after someone leaves
  the bed.
- **Taps** fires `double_tap`, `triple_tap` or `quad_tap`.
- **Cover buttons**, on a Pod with a Pod 5 hub or cover, fires `plus`, `minus`
  or `center`. A Pod 5 hub with a Pod 5 cover has no tap zones, so it has no
  Taps entity and its plus and minus arrive as Cover buttons.
- **Automations on Taps or Cover buttons:** use the **Event received** trigger
  and pick the event type. Home Assistant's **Button pressed** trigger never
  fires for them.
- **Pause schedule** pauses tonight only.
- **One-time alarm** rings at the next time the clock reads One-time alarm
  time, in the Pod's time zone.
- **Setting a temperature** counts as a change by hand, as in the Nightstand
  app. Turning a side on or off does not.
- **Software update** reads Nightstand's release list from GitHub. Install
  updates from the Nightstand app.
- **Updates:** Pod status and presence are pushed as they change, and
  everything is also polled every 30 seconds.

## Credits

Forked from [hass-free-sleep](https://github.com/Mrtenz/hass-free-sleep) by
[Maarten Zuidhoorn](https://github.com/Mrtenz). Most of the code here is
his.

## License

MIT. See [LICENSE](LICENSE).
