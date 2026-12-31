"""Classes to represent a Free Sleep Pod device and its sides."""

from datetime import UTC, datetime, time, timedelta, tzinfo
from typing import Any

from aiohttp import ClientResponseError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util

from .constants import DOMAIN, PodSide
from .coordinator import FreeSleepCoordinator, PodState
from .utils import is_schedule_paused, next_occurrence, tonight_only_end


class Pod:
  """A class that represents a Free Sleep Pod device."""

  manufacturer: str = 'Eight Sleep'

  host: str

  def __init__(
    self,
    hass: HomeAssistant,
    coordinator: FreeSleepCoordinator,
    entry: ConfigEntry,
    host: str,
  ) -> None:
    """
    Initialize the Free Sleep Pod device.

    :param hass: The Home Assistant instance.
    :param coordinator: The data update coordinator for the pod.
    :param entry: The configuration entry.
    :param host: The host address of the Free Sleep Pod device.
    """
    self.coordinator = coordinator
    self.api = coordinator.api

    name = coordinator.data['status']['hubVersion']

    self.id = entry.entry_id
    self.model = name
    self.host = host
    self.name = name
    self.sides = [
      Side(coordinator, self, 'left'),
      Side(coordinator, self, 'right'),
    ]
    # Side devices link to this one by registry id.
    self.device_id = (
      dr.async_get(hass)
      .async_get_or_create(config_entry_id=entry.entry_id, **self.device_info)
      .id
    )

  @property
  def device_info(self) -> dict:
    """
    Return device information for the Free Sleep Pod. This is used by Home
    Assistant to group entities under a single device.

    :return: A dictionary containing device information.
    """
    return {
      'identifiers': {(DOMAIN, self.id)},
      'name': self.name,
      'manufacturer': self.manufacturer,
      'model': self.model,
      'configuration_url': self.host,
    }

  async def set_prime_daily(self, enabled: bool) -> None:
    """
    Enable or disable daily priming for the Free Sleep Pod device.

    :param enabled: True to enable daily priming, False to disable.
    """
    json_data = {'primePodDaily': {'enabled': enabled}}
    await self.api.update_settings(json_data)

    data = self.coordinator.data
    data['settings']['primePodDaily']['enabled'] = enabled
    self.coordinator.async_set_updated_data(data, settings_only=True)

  async def set_prime_daily_time(self, time: str) -> None:
    """
    Set the daily priming time for the Free Sleep Pod device.

    :param time: The desired priming time in HH:MM format.
    """
    json_data = {'primePodDaily': {'time': time}}
    await self.api.update_settings(json_data)

    data = self.coordinator.data
    data['settings']['primePodDaily']['time'] = time
    self.coordinator.async_set_updated_data(data, settings_only=True)

  async def set_reboot_daily(self, enabled: bool) -> None:
    """
    Enable or disable daily rebooting for the Free Sleep Pod device.

    :param enabled: True to enable daily rebooting, False to disable.
    """
    json_data = {'rebootDaily': enabled}
    await self.api.update_settings(json_data)

    data = self.coordinator.data
    data['settings']['rebootDaily'] = enabled
    self.coordinator.async_set_updated_data(data, settings_only=True)

  async def set_led_brightness(self, brightness: int) -> None:
    """
    Set the LED brightness for the Free Sleep Pod device.

    :param brightness: The desired brightness level (0-100).
    """
    json_data = {'settings': {'ledBrightness': brightness}}
    await self.api.update_device_status(json_data)

    data = self.coordinator.data
    data['status']['settings']['ledBrightness'] = brightness
    self.coordinator.async_set_updated_data(data)

  async def prime(self) -> None:
    """Prime the Free Sleep Pod device."""
    json_data = {'isPriming': True}
    await self.api.update_device_status(json_data)

    data = self.coordinator.data
    data['status']['isPriming'] = True
    self.coordinator.async_set_updated_data(data)

  async def reboot(self) -> None:
    """Reboot the Free Sleep Pod device."""
    await self.api.run_jobs(['reboot'])


class Side:
  """A class that represents a side of a Free Sleep Pod device."""

  def __init__(
    self,
    coordinator: FreeSleepCoordinator,
    pod: Pod,
    side: PodSide,
  ) -> None:
    """
    Initialize the Free Sleep Pod side.

    :param coordinator: The data update coordinator for the pod.
    :param pod: The Free Sleep Pod instance.
    :param side: The side of the pod ('left' or 'right').
    """
    self.coordinator = coordinator
    self.pod = pod
    self.type = side
    self.id = f'{pod.id}_{side}'
    # By physical side, since the person's name moves on Swap sides.
    self.name = f'{pod.model} {side} side'

  @property
  def device_info(self) -> dict:
    """
    Return device information for the Free Sleep Pod. This is used by Home
    Assistant to group entities under a single device.

    :return: A dictionary containing device information.
    """
    # Older Home Assistant versions link devices by identifier only.
    via = (
      {'via_device_id': self.pod.device_id}
      if 'via_device_id' in dr.DeviceInfo.__annotations__
      else {'via_device': (DOMAIN, self.pod.id)}
    )
    return {
      'identifiers': {(DOMAIN, self.id)},
      'name': self.name,
      'manufacturer': self.pod.manufacturer,
      'model': self.pod.model,
      **via,
    }

  @property
  def zone(self) -> tzinfo | None:
    """Return the Pod's time zone."""
    return dt_util.get_time_zone(
      self.coordinator.data['settings'].get('timeZone') or 'UTC'
    )

  def get_side_data(self, data: PodState) -> dict[str, Any]:
    """
    Get the data for this side of the Free Sleep Pod device.

    :param data: The complete pod state data.
    :return: A dictionary containing the status and settings for this side.
    """
    return {
      'status': data['status'][self.type],
      'settings': data['settings'][self.type],
      'vitals': data['vitals'][self.type],
      'presence': data['presence'][self.type],
      'sleep_score': data['sleep_score'][self.type],
      'sleep_record': data['sleep_record'][self.type],
      'next_alarm': data['next_alarm'].get(self.type),
      'missed_alarm': max(
        (
          alarm for alarm in data['missed_alarms'] if alarm['side'] == self.type
        ),
        key=lambda alarm: (
          dt_util.parse_datetime(alarm['at'])
          or datetime.min.replace(tzinfo=UTC)
        ),
        default=None,
      ),
      'bed_temperature': (data['status'].get('sensorTemps') or {}).get(
        f'{self.type}C'
      ),
    }

  async def set_active(self, active: bool) -> None:
    """
    Set the active state for this side of the Free Sleep Pod device.

    :param active: The desired active state (True for on, False for off).
    """
    json_data = {self.type: {'isOn': active}}
    await self.pod.api.update_device_status(json_data)

    data = self.coordinator.data
    data['status'][self.type]['isOn'] = active
    self.coordinator.async_set_updated_data(data)

  async def set_target_temperature(self, temperature_f: float) -> None:
    """
    Set the target temperature for this side of the Free Sleep Pod device.

    :param temperature_f: The desired target temperature in Fahrenheit.
    """
    json_data = {self.type: {'targetTemperatureF': temperature_f}}
    await self.pod.api.update_device_status(json_data)

    data = self.coordinator.data
    data['status'][self.type]['targetTemperatureF'] = temperature_f
    self.coordinator.async_set_updated_data(data)

  async def stop_alarm(self) -> None:
    """Stop the alarm vibration on this side of the Free Sleep Pod device."""
    await self.pod.api.update_device_status(
      {self.type: {'isAlarmVibrating': False}}
    )
    # Not async_request_refresh, which waits out the cooldown of a recent poll.
    await self.coordinator.async_refresh()

  async def snooze_alarm(self) -> None:
    """Snooze the ringing alarm on this side."""
    try:
      await self.pod.api.snooze_alarm(self.type)
    except ClientResponseError as error:
      # 409 means no alarm is ringing on this side.
      if error.status == 409:
        raise HomeAssistantError(error.message) from error
      raise
    await self.coordinator.async_refresh()

  async def set_schedule_pause(self, paused: bool) -> None:
    """
    Pause this side's schedule for tonight only, or resume it.

    :param paused: True to pause until tonight's end, False to resume.
    """
    expires_at = ''
    if paused:
      now = datetime.now(self.zone)
      sleeps = await self.pod.api.fetch_sleeps(
        self.type, now, now + timedelta(days=1)
      )
      power_offs = [
        parsed
        for sleep in sleeps
        for event in sleep.get('events', [])
        if event.get('kind') == 'power-off'
        and (parsed := dt_util.parse_datetime(event['at'])) is not None
      ]
      end = tonight_only_end(power_offs, now)
      stored = (
        self.coordinator.data['settings'][self.type]
        .get('scheduleOverrides', {})
        .get('pause')
      )
      # A pause set in the app that lasts past tonight already covers it.
      if is_schedule_paused(stored, dt_util.utcnow()) and (
        (stored_end := dt_util.parse_datetime(stored.get('expiresAt') or ''))
        is None
        or stored_end >= end
      ):
        return
      expires_at = end.isoformat(timespec='seconds')

    pause = {'active': paused, 'expiresAt': expires_at}
    try:
      await self.pod.api.update_settings(
        {self.type: {'scheduleOverrides': {'pause': pause}}}
      )
    except ClientResponseError as error:
      if error.status == 400:
        raise HomeAssistantError(error.message) from error
      raise

    data = self.coordinator.data
    data['settings'][self.type].setdefault('scheduleOverrides', {})['pause'] = (
      pause
    )
    self.coordinator.async_set_updated_data(data, settings_only=True)

  def one_off_alarm_at(self) -> datetime | None:
    """Return the stored fire time of this side's one-time alarm, if any."""
    alarm = self.coordinator.data['settings'][self.type].get('oneOffAlarm', {})
    return dt_util.parse_datetime(alarm.get('fireAt') or '')

  async def set_one_off_alarm(self, enabled: bool) -> None:
    """
    Turn this side's one-time alarm on at its stored time of day, or off.

    :param enabled: True to ring at the stored time, or at the next occurrence
      of its time of day once it has passed.
    """
    alarm: dict[str, Any] = {'enabled': False}
    if enabled:
      at = self.one_off_alarm_at()
      if at is None:
        raise HomeAssistantError('Set One-time alarm time first.')  # noqa: TRY003
      fire_at = (
        at.isoformat(timespec='seconds')
        if at > dt_util.utcnow()
        else self._next_fire_at(at.astimezone(self.zone).time())
      )
      alarm = {'enabled': True, 'fireAt': fire_at}
    await self._update_one_off_alarm(alarm)

  async def set_one_off_alarm_time(self, at: time) -> None:
    """
    Set the time of day this side's one-time alarm rings, leaving it on or off.

    :param at: The time of day in the Pod's time zone.
    """
    await self._update_one_off_alarm({'fireAt': self._next_fire_at(at)})

  def _next_fire_at(self, at: time) -> str:
    return next_occurrence(at, datetime.now(self.zone)).isoformat(
      timespec='seconds'
    )

  async def _update_one_off_alarm(self, alarm: dict[str, Any]) -> None:
    await self.pod.api.update_settings({self.type: {'oneOffAlarm': alarm}})

    data = self.coordinator.data
    data['settings'][self.type].setdefault('oneOffAlarm', {}).update(alarm)
    self.coordinator.async_set_updated_data(data, settings_only=True)

  async def set_away_mode(self, enabled: bool) -> None:
    """
    Enable or disable away mode for this side of the Free Sleep Pod device.

    :param enabled: True to enable away mode, False to disable.
    """
    json_data = {self.type: {'awayMode': enabled}}
    await self.pod.api.update_settings(json_data)

    data = self.coordinator.data
    data['settings'][self.type]['awayMode'] = enabled
    self.coordinator.async_set_updated_data(data, settings_only=True)
