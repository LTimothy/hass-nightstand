"""Utility functions used in the Free Sleep integration."""

from collections.abc import Iterable, Mapping
from datetime import UTC, datetime, time, timedelta
from typing import Any

from awesomeversion import AwesomeVersion, AwesomeVersionStrategy
from homeassistant.util import dt as dt_util

from .constants import PRESENCE_STALE_S


def tonight_only_end(power_offs: Iterable[datetime], now: datetime) -> datetime:
  """
  Return when a Tonight only pause ends, as the Nightstand app computes it:
  the next power off when it is due within a day, otherwise noon, today
  before 6 AM and tomorrow after that.

  :param power_offs: The side's scheduled power offs.
  :param now: The current time in the Pod's time zone.
  :return: The end of the pause in the Pod's time zone.
  """
  # Compared in UTC, as aware times sharing a zone compare by wall time.
  now_utc = now.astimezone(UTC)
  off = min(
    (at for at in power_offs if at.astimezone(UTC) > now_utc), default=None
  )
  if off is not None and off.astimezone(UTC) - now_utc <= timedelta(days=1):
    return off.astimezone(now.tzinfo)

  noon = now.replace(hour=12, minute=0, second=0, microsecond=0)
  return noon if now.hour < 6 else noon + timedelta(days=1)


def next_occurrence(at: time, now: datetime) -> datetime:
  """
  Return the next time the clock reads `at`: today if still ahead, otherwise
  tomorrow.

  :param at: The time of day.
  :param now: The current time in the Pod's time zone.
  """
  today = now.replace(
    hour=at.hour, minute=at.minute, second=at.second, microsecond=0
  )
  return today if today > now else today + timedelta(days=1)


def is_schedule_paused(pause: dict[str, Any] | None, now: datetime) -> bool:
  """
  Return whether a side's schedule is paused, by the server's rule: while
  active, and before its end if it has one.

  :param pause: The side's `scheduleOverrides.pause`, if any.
  :param now: The current time.
  """
  if not pause or not pause.get('active'):
    return False
  if not pause.get('expiresAt'):
    return True
  end = dt_util.parse_datetime(pause['expiresAt'])
  return end is not None and now < end


def is_one_off_alarm_set(alarm: dict[str, Any] | None, now: datetime) -> bool:
  """
  Return whether a side's one-time alarm will ring: enabled, with a fire
  time still ahead.

  :param alarm: The side's `oneOffAlarm`, if any.
  :param now: The current time.
  """
  if not alarm or not alarm.get('enabled'):
    return False
  at = dt_util.parse_datetime(alarm.get('fireAt') or '')
  return at is not None and at > now


def is_presence_fresh(presence: dict[str, Any], now: datetime) -> bool:
  """
  Return whether a side's presence was reported recently enough to trust.

  :param presence: The side's entry from `/api/metrics/presence`.
  :param now: The current time.
  """
  at = dt_util.parse_datetime(presence.get('lastUpdatedAt') or '')
  return at is not None and now - at <= timedelta(seconds=PRESENCE_STALE_S)


def one_off_alarms_on(data: Mapping[str, Any]) -> bool:
  """Return whether the One-time alarm feature is on in Nightstand."""
  return bool(data['settings'].get('features', {}).get('oneOffAlarms'))


# Lower is more stable, as in the app's CHANNEL_RANK.
CHANNEL_RANK = {'stable': 0, 'beta': 1}


def latest_release(releases: list[Any], channel: str) -> str | None:
  """
  Return the newest release version a channel offers, as the Nightstand
  app's releasesForChannel picks it: releases on that channel or a more
  stable one, with prereleases only on beta. Malformed entries are skipped.

  :param releases: The `releases` entries of releases.json.
  :param channel: The Pod's `updateChannel`; unknown values mean stable.
  """
  rank = CHANNEL_RANK.get(channel, 0)
  versions = [
    version
    for release in releases
    if isinstance(release, dict)
    and release.get('kind') in ('agent', 'bundle')
    and isinstance(release.get('version'), str)
    and isinstance(release.get('channel'), str)
    and CHANNEL_RANK.get(release['channel'], rank + 1) <= rank
    and (version := AwesomeVersion(release['version'])).strategy
    == AwesomeVersionStrategy.SEMVER
    and (rank > 0 or version.modifier is None)
  ]
  return str(max(versions)) if versions else None
