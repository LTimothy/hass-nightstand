# Nightstand for Home Assistant

A Home Assistant integration for
[Nightstand](https://github.com/LTimothy/nightstand), which gives local
control of Eight Sleep Pods. It is based on
[Mrtenz/hass-free-sleep](https://github.com/Mrtenz/hass-free-sleep).

Not affiliated with, endorsed by, or supported by Eight Sleep, Inc.

## Requirements

- Nightstand 3.12.0 or newer
- Home Assistant 2026.8 or newer

## Install

On Home Assistant 2026.11 or newer:

1. Under Settings > Marketplace, select Add from link and enter
   `https://github.com/LTimothy/hass-nightstand`. Custom repositories need
   the GitHub connection.
2. Select Install. The Nightstand setup opens; enter the Pod's address with
   its port, for example `http://10.0.0.5:3000`.

On Home Assistant 2026.8 to 2026.10, with HACS:

1. In HACS, open the menu, choose Custom repositories, and add
   `https://github.com/LTimothy/hass-nightstand` with the type Integration.
2. Download Nightstand in HACS and restart Home Assistant.
3. Under Settings > Devices & services, add the Nightstand integration and
   enter the Pod's address with its port, for example `http://10.0.0.5:3000`.

## What you get

One device for the Pod and one for each side of the bed.

- Each side: temperature and power, away mode, pause schedule, presence,
  bed temperature, heart rate, breathing rate, sleep score, Got into bed and Got out of bed (off by default), the
  next alarm scheduled, Missed alarm, Alarm ringing, Stop alarm and Snooze alarm
  buttons, One-time alarm and One-time alarm time, and events for
  taps and, with a Pod 5 cover or hub, cover buttons
- Pod: priming, water level, room temperature, LED brightness, daily priming
  and its time, restart before priming, Prime now, Restart, and Software
  update

Taps fires `double_tap`, `triple_tap` or `quad_tap`. Cover buttons fires
`plus`, `minus` or `center`, with the number of clicks.

Presence, heart rate, breathing rate, and room and bed temperature need
Biometrics turned on in Nightstand. Cover button events need Biometrics, or
Cover buttons or a center button action turned on in Nightstand; without
Biometrics, presses arrive 15 to 25 seconds late. Room and bed temperature
are not reported by every Pod. Presence, room temperature and bed
temperature are unknown when Nightstand has had no report for 5 minutes.

Sleep score is the 0 to 100 score of the newest sleep record that ended in
the last 48 hours. Nightstand writes a night's record by noon, Pod time, and
the score is checked every 15 minutes. It needs Biometrics and the Sleep
score feature turned on in Nightstand. Got into bed and Got out of bed come
from the same record.

Software update shows when a newer Nightstand release is out on the channel
chosen under Settings > Software. Home Assistant reads the release list from
GitHub every 6 hours; install it from the Nightstand app.

Snooze alarm stops a ringing alarm and rings it again after the snooze time
set for that side's Snooze alarm tap in Nightstand, or 5 minutes if no tap is
set to snooze. Stop alarm also cancels a snoozed alarm.

One-time alarm turns that side's one-time alarm on or off, and One-time
alarm time sets when it rings, in the Pod's time zone. Turning it on sets it
for the next time the clock reads that time. It uses the vibration strength, pattern and length last saved in
Nightstand, and needs One-time alarm turned on under Features.

Missed alarm is on while that side has an alarm that was due but did not
ring, with the newest one's time and reason as the `at` and `reason`
attributes. It turns off when dismissed in Nightstand or after 7 days.

A side that is off when its next alarm comes rings only if Ring alarms when
the side is off is turned on in Nightstand.

Turning Pause schedule on pauses that side's schedule for tonight only.
Turning it off resumes the schedule, which can turn the side on if its night
is in progress.

## Notes

- On a Pod 5 hub, one cover button press fires both a Taps event and a Cover
  buttons event. Automate on one of them.
- A tap or press made while the event stream is disconnected is not delivered
  later.
- Pod status and presence are pushed as they change. Everything is also
  polled every 30 seconds, apart from the sleep score and the release list.
- Setting a temperature from Home Assistant counts as a change by hand, as
  in the Nightstand app: if that side's next scheduled change is within 3
  hours, its scheduled temperature changes are skipped for 12 hours, and a
  Smart Schedule night holds its curve instead. Turning a side on or off
  does not.
- `plus` is the top button, even with Swap plus and minus on in Nightstand.
- The `execute` and `set_schedule` services from hass-free-sleep are not
  included. Edit schedules in the Nightstand app.
- The integration uses its own domain, `nightstand`, so it installs beside
  hass-free-sleep.
- Nightstand has no login. Anyone who can reach the Pod's address can control
  it, so keep it on a trusted network.

## Credits

Based on [Mrtenz/hass-free-sleep](https://github.com/Mrtenz/hass-free-sleep)
by Maarten Zuidhoorn. Most of the code here is his. For other free-sleep
servers, use that integration.

## License

MIT, the same terms as hass-free-sleep. See [LICENSE](LICENSE).
