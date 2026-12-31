"""
A module that defines the data update coordinator for Free Sleep Pod devices,
which is responsible for fetching and updating the device state periodically.
"""

from asyncio import gather
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, TypedDict, get_args

from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import (
  DataUpdateCoordinator,
  UpdateFailed,
)

from .api import FreeSleepAPI
from .constants import (
  RELEASES_INTERVAL_S,
  RELEASES_RETRY_S,
  SLEEP_SCORE_INTERVAL_S,
  PodSide,
)
from .logger import log
from .utils import is_presence_fresh

POLL_INTERVAL_S = 30


class PodState(TypedDict):
  """A class that represents the state of a Free Sleep Pod device."""

  services: dict[str, Any]
  settings: dict[str, Any]
  status: dict[str, Any]
  vitals: dict[PodSide, Any]
  presence: dict[PodSide, Any]
  sleep_score: dict[PodSide, int | None]
  sleep_record: dict[PodSide, dict[str, Any] | None]
  next_alarm: dict[str, Any]
  releases: list[Any] | None
  missed_alarms: list[dict[str, Any]]


class FreeSleepCoordinator(DataUpdateCoordinator[PodState]):
  """A class that coordinates data updates for a Free Sleep Pod device."""

  def __init__(
    self,
    hass: HomeAssistant,
    api: FreeSleepAPI,
    config_entry: ConfigEntry | None = None,
  ) -> None:
    """
    Initialize the Free Sleep Coordinator.

    :param hass: The Home Assistant instance.
    :param api: The Free Sleep API instance.
    """
    super().__init__(
      hass,
      log,
      name='Nightstand Coordinator',
      update_method=self._async_update_data,
      update_interval=timedelta(seconds=POLL_INTERVAL_S),
      config_entry=config_entry,
    )

    self.api = api
    self.presence_false_since: dict[PodSide, datetime] = {}
    self.sleep_score_fetched_at: datetime | None = None
    self.releases_due_at: datetime | None = None
    self._event_listeners: list[Callable[[str, dict[str, Any]], None]] = []
    self._writes = 0
    self._status_writes = 0

  @callback
  def async_set_updated_data(
    self, data: PodState, *, settings_only: bool = False
  ) -> None:
    """Show a write at once, and keep it from a poll already under way."""
    self._writes += 1
    if not settings_only:
      self._status_writes += 1
    super().async_set_updated_data(data)

  def _track_presence(self, side: PodSide, present: bool) -> None:
    """Record when a side's presence was lost, for the vitals grace window."""
    if present:
      self.presence_false_since.pop(side, None)
    elif side not in self.presence_false_since:
      self.presence_false_since[side] = datetime.now(UTC)

  @callback
  def subscribe_events(
    self, listener: Callable[[str, dict[str, Any]], None]
  ) -> Callable[[], None]:
    """
    Subscribe to tap and button frames.

    :param listener: Called with the channel and payload of each frame.
    :return: A callback that unsubscribes the listener.
    """
    self._event_listeners.append(listener)
    return lambda: self._event_listeners.remove(listener)

  @callback
  def handle_frame(self, envelope: Any) -> None:  # noqa: ANN401
    """
    Merge one event stream frame into the coordinator data.

    :param envelope: The parsed frame, `{"channel": ..., "payload": ...}`.
    """
    if self.data is None or not isinstance(envelope, dict):
      return

    channel = envelope.get('channel')
    payload = envelope.get('payload')
    if not isinstance(payload, dict):
      return

    if channel == 'device-status':
      data = self.data.copy()
      data['status'] = {**data['status'], **payload}
      # Not async_set_updated_data, which would reset the poll timer.
      self.data = data
      self.async_update_listeners()
      return

    if channel == 'job-event':
      name = str(payload.get('jobName', ''))
      # A schedule rebuild or an alarm can move the next alarm.
      if (
        name == 'setupJobs' and payload.get('status') == 'ok'
      ) or name.startswith('alarm-'):
        self.hass.async_create_task(self.async_request_refresh())
      return

    side = payload.get('side')
    if side not in get_args(PodSide):
      return

    if channel == 'presence' and isinstance(payload.get('present'), bool):
      present = payload['present']
      self._track_presence(side, present)
      data = self.data.copy()
      data['presence'] = {
        **data['presence'],
        side: {**data['presence'][side], 'present': present},
      }
      self.data = data
      self.async_update_listeners()
    elif channel in ('tap', 'button'):
      for listener in list(self._event_listeners):
        listener(channel, payload)

  async def _async_update_data(self) -> PodState:
    """
    Fetch the latest data from the Free Sleep Pod device.

    :return: A `PodState` dictionary containing the latest status, settings, and
    vitals.
    """
    before = self.data.copy() if self.data else None
    writes = self._writes
    status_writes = self._status_writes
    try:
      # In order, as requests share one lock, so a poll stops at a failure.
      status = await self.api.fetch_device_status()
      settings = await self.api.fetch_settings()
      vitals_left = await self.api.fetch_vitals('left')
      vitals_right = await self.api.fetch_vitals('right')
      services = await self.api.fetch_services()
      presence = await self.api.fetch_presence()
      next_alarm = await self.api.fetch_next_alarm()
      missed_alarms = await self.api.fetch_missed_alarms()
    except Exception as error:
      # Home Assistant logs the first failure and the recovery.
      reason = str(error) or type(error).__name__
      message = f'Could not fetch data from "{self.api.host}": {reason}'
      raise UpdateFailed(message) from error
    sleep_score, sleep_record = await self._fetch_sleep_score()
    releases = await self._fetch_releases()

    # A frame merged during the fetches is newer than the poll.
    if self.data and before and self.data['status'] is not before['status']:
      status = self.data['status']
    # So is a write, which changes the data in place.
    if self.data and self._status_writes != status_writes:
      status = self.data['status']
    if self.data and self._writes != writes:
      settings = self.data['settings']

    vitals_dict: dict[PodSide, Any] = {
      'left': vitals_left,
      'right': vitals_right,
    }

    presence_dict: dict[PodSide, Any] = {
      'left': presence.get('left') or {},
      'right': presence.get('right') or {},
    }
    if self.data and before and self.data['presence'] is not before['presence']:
      presence_dict = self.data['presence']

    for side in get_args(PodSide):
      self._track_presence(side, bool(presence_dict[side].get('present')))

    return PodState(
      services=services,
      settings=settings,
      status=status,
      vitals=vitals_dict,
      presence=presence_dict,
      sleep_score=sleep_score,
      sleep_record=sleep_record,
      next_alarm=next_alarm,
      releases=releases,
      missed_alarms=missed_alarms,
    )

  async def _fetch_releases(self) -> list[Any] | None:
    """Return the release list, fetched every 6 hours once it succeeds."""
    previous = self.data['releases'] if self.data else None
    now = datetime.now(UTC)
    if self.releases_due_at and now < self.releases_due_at:
      return previous

    try:
      releases = await self.api.fetch_releases()
    except (TimeoutError, ClientError, ValueError, TypeError) as error:
      log.warning(f'Could not fetch the Nightstand release list: {error}')
      self.releases_due_at = now + timedelta(seconds=RELEASES_RETRY_S)
      return previous

    self.releases_due_at = now + timedelta(seconds=RELEASES_INTERVAL_S)
    return releases

  async def _fetch_sleep_score(
    self,
  ) -> tuple[dict[PodSide, int | None], dict[PodSide, dict[str, Any] | None]]:
    """Return the sleep scores and records, fetched at most every 15 min."""
    previous: tuple[
      dict[PodSide, int | None], dict[PodSide, dict[str, Any] | None]
    ] = (
      (self.data['sleep_score'], self.data['sleep_record'])
      if self.data
      else ({'left': None, 'right': None}, {'left': None, 'right': None})
    )
    now = datetime.now(UTC)
    if (
      self.sleep_score_fetched_at
      and now - self.sleep_score_fetched_at
      < timedelta(seconds=SLEEP_SCORE_INTERVAL_S)
    ):
      return previous

    self.sleep_score_fetched_at = now
    try:
      left, right = await gather(
        self.api.fetch_sleep_score('left'),
        self.api.fetch_sleep_score('right'),
      )
    except (
      TimeoutError,
      ClientError,
      ValueError,
      KeyError,
      TypeError,
      AttributeError,
    ) as error:
      # The score changes daily, so a failed fetch keeps the last one.
      log.warning(f'Could not fetch the sleep score: {error}')
      return previous

    return (
      {'left': left[1], 'right': right[1]},
      {'left': left[0], 'right': right[0]},
    )

  def is_vitals_valid(self, side: PodSide, grace_minutes: int = 5) -> bool:
    """
    Return True if vitals should be displayed for the given side.

    Stays True for up to `grace_minutes` after presence is lost, so brief
    detection gaps don't immediately blank the sensors. False while presence
    itself is unknown.

    :param side: The side of the pod ("left" or "right").
    :param grace_minutes: How long to keep showing vitals after presence is
      lost.
    """
    if self.data is None:
      return False

    presence = self.data['presence'][side]
    enabled = self.data['services']['biometrics']['enabled']
    if not enabled or not is_presence_fresh(presence, datetime.now(UTC)):
      return False

    if presence.get('present'):
      return True

    since = self.presence_false_since.get(side)
    if since is None:
      return False

    return datetime.now(UTC) - since < timedelta(minutes=grace_minutes)
