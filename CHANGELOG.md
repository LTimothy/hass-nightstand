# Changelog

Notable changes to Nightstand for Home Assistant, in its own version stream
starting at 0.1.0. This integration is a fork of
[hass-free-sleep](https://github.com/Mrtenz/hass-free-sleep) by
[Maarten Zuidhoorn](https://github.com/Mrtenz), and most of the code here is
his; for the history before 0.1.0, see that repository. How a release is cut
is in [docs/RELEASING.md](docs/RELEASING.md).

## [0.1.5] - 2026-12-31

Stops old heart and breathing rates from staying on screen, and keeps fresh Pod readings when a setting is changed during an update.

### Fixes

- Heart rate and breathing rate show as unknown when the Pod's presence data
  is more than 5 minutes old or Biometrics is off, the same as the presence
  sensor. They still stay for up to 5 minutes after someone leaves the bed.
  After the Pod restarts with someone in bed, they can be unknown for up to
  about 90 seconds.
- Changing a setting, such as Away mode or Pause schedule, while Home
  Assistant is polling the Pod no longer discards the status from that poll.
- Reconfiguring a Pod to an address that another entry already uses is
  refused.
- A release with an invalid channel is skipped when checking for Nightstand
  updates, and empty presence data for a side reads as no data. Before, both
  caused an error.

Still needs Nightstand 3.12.0 or newer and Home Assistant 2025.11 or newer.

Checked on: Home Assistant 2026.12 with a Pod 5 running Nightstand 3.13.4: heart rate after leaving bed, Away mode, Pause schedule and daily priming during a poll, reconfiguring to the same address, and Biometrics off and on; no nights yet.

## [0.1.4] - 2026-12-27

Keeps the bed's climate entity working when the Pod has no current temperature yet.

### Fixes

- The climate entity for a side no longer goes missing or stops updating
  when the Pod leaves out that side's current temperature, which can happen
  for a short time after it starts. The temperature shows as unknown until a
  reading arrives.

Still needs Nightstand 3.12.0 or newer and Home Assistant 2025.11 or newer.

Checked on: Home Assistant 2026.11 on a Mac with a Pod 5 running Nightstand 3.13.4 code: with one side's temperature hidden, both climate entities load, that side shows unknown, and the reading returns with the next update, where 0.1.3 did not load that side; no nights yet.

## [0.1.3] - 2026-12-01

Steps the bed temperature by 1 °F, keeps the last sleep score when a new one cannot be read, and stops a change made in Home Assistant from flipping back for a moment.

### Fixes

- The bed temperature steps by 1 °F, the same as the Pod and the Nightstand
  app. On a Home Assistant set to metric, temperatures show in °C and step
  by 0.5.
- A sleep score from the Pod that cannot be read keeps the last score, and
  the other entities keep updating. Before, the whole update failed.
- A temperature or power change made in Home Assistant no longer flips back
  for a moment when a poll that started before it finishes after it.

Nightstand 3.12.3 refuses a request that reaches the Pod by a name other than an IP address, a local name such as `eight-pod.local` or `eight-pod.lan`, or a Tailscale name. If this integration was set up with another name, such as `eight-pod.fritz.box`, reconfigure it with the Pod's IP address, or set `ALLOWED_ORIGIN` on the Pod to that name as an origin, for example `http://eight-pod.fritz.box:3000`.

Still needs Nightstand 3.12.0 or newer and Home Assistant 2025.11 or newer.

Checked on: Home Assistant 2026.11 on a Raspberry Pi 4 with a Pod 5 running Nightstand 3.12.3 code: both climate entities step by 1 °F and all 38 entities load; the test suite on Home Assistant 2025.11 and 2026.11; no nights yet.

## [0.1.2] - 2026-11-29

Nightstand is now in the HACS default list, so it can be found by searching in the Home Assistant Marketplace or in HACS.

### Changed

- Heart rate and breathing rate average the last 10 minutes instead of 5.
  The Pod saves a reading every few minutes during sleep, so the shorter
  window often held none and the sensors flickered to unknown.
- The README install steps start with search.

Still needs Nightstand 3.12.0 or newer and Home Assistant 2025.11 or newer.

## [0.1.1] - 2026-11-28

Supports Home Assistant 2025.11 or newer, down from 2026.8.

### Fixes

- The left and right side devices no longer fail to set up on Home
  Assistant versions that link devices by identifier only, such as 2025.11.

### Changed

- CI now runs the tests on Home Assistant 2025.11, 2026.8, 2026.10 and
  2026.11.

Still needs Nightstand 3.12.0 or newer.

Checked on: tests on each of those Home Assistant versions; a live Pod session ran on 2026.11 only.

## [0.1.0] - 2026-11-28

First release of the Nightstand integration for Home Assistant, forked from [hass-free-sleep](https://github.com/Mrtenz/hass-free-sleep) by @Mrtenz.

### Added

- Live updates over Nightstand's event stream, with polling as a fallback.
- One device for the Pod and one for each side: temperature and power,
  presence, vitals, sleep score, alarms (next, missed, ringing, stop,
  snooze, one-time alarm), pause schedule, priming, software update, and
  tap and cover button events.

Install steps and the full entity list are in the [README](https://github.com/LTimothy/hass-nightstand#readme).

Needs Nightstand 3.12.0 or newer and Home Assistant 2026.8 or newer.

Checked on: a Pod 5 with a Pod 5 cover and Home Assistant 2026.11: setting, ringing, snoozing and stopping a one-time alarm, pausing, power, and one Cover buttons event per plus, minus and center press. Not checked: Pod 3 and Pod 4, Home Assistant 2026.8 to 2026.10.
