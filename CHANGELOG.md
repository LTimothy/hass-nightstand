# Changelog

Notable changes to Nightstand for Home Assistant, in its own version stream
starting at 0.1.0. This integration is a fork of
[hass-free-sleep](https://github.com/Mrtenz/hass-free-sleep) by
[Maarten Zuidhoorn](https://github.com/Mrtenz), and most of the code here is
his; for the history before 0.1.0, see that repository. How a release is cut
is in [docs/RELEASING.md](docs/RELEASING.md).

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
