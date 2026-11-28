"""
Time platform for Free Sleep Pod integration.

This module is loaded automatically by Home Assistant to set up time entities
for the Free Sleep Pod integration.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import time
from typing import Any

from homeassistant.components.time import TimeEntity, TimeEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import (
  CoordinatorEntity,
  DataUpdateCoordinator,
)

from .constants import DOMAIN
from .coordinator import FreeSleepCoordinator
from .pod import Pod, Side
from .utils import one_off_alarms_on


@dataclass(frozen=True)
class FreeSleepTimeDescription(TimeEntityDescription):
  """A class that describes Free Sleep Pod time entities."""

  name: str
  get_value: Callable[[dict[str, Any]], str | time] | None = None
  set_value: Callable[[Pod, str], Awaitable[None]] | None = None


POD_TIMES: tuple[FreeSleepTimeDescription, ...] = (
  FreeSleepTimeDescription(
    name='Prime daily time',
    entity_category=EntityCategory.CONFIG,
    key='prime_daily_time',
    translation_key='prime_daily_time',
    get_value=lambda data: data['settings']['primePodDaily']['time'],
    set_value=lambda pod, value: pod.set_prime_daily_time(value),
  ),
)


async def async_setup_entry(
  hass: HomeAssistant,
  entry: ConfigEntry,
  async_add_entities: AddEntitiesCallback,
) -> None:
  """
  Set up time entities for the Free Sleep pod.

  :param hass: The Home Assistant instance.
  :param entry: The configuration entry.
  :param async_add_entities: Callback to add entities.
  """
  pod, coordinator = hass.data[DOMAIN][entry.entry_id]

  side_switches = [
    FreeSleepTime(coordinator, pod, description) for description in POD_TIMES
  ]

  async_add_entities(side_switches)
  async_add_entities(OneOffAlarmTime(coordinator, side) for side in pod.sides)


class FreeSleepTime(CoordinatorEntity, TimeEntity):
  """A class that represents a time for a Free Sleep Pod."""

  entity_description: FreeSleepTimeDescription

  _attr_has_entity_name = True

  def __init__(
    self,
    coordinator: DataUpdateCoordinator,
    pod: Pod,
    description: FreeSleepTimeDescription,
  ) -> None:
    """
    Initialize the Free Sleep Pod number entity.

    :param coordinator: The data update coordinator.
    :param pod: The Free Sleep Pod instance.
    :param description: The entity description.
    """
    super().__init__(coordinator)

    self.pod = pod
    self.entity_description = description
    self._attr_name = description.name
    self._attr_unique_id = f'{pod.id}_{description.key}'

  @property
  def device_info(self) -> dict:
    """
    Return device information for the Free Sleep Pod. This is used by Home
    Assistant to group entities under a single device.

    :return: A dictionary containing device information.
    """
    return self.pod.device_info

  @property
  def native_value(self) -> time | None:
    """
    Return the current value of the time entity.

    :return: The current value.
    """
    if self.entity_description.get_value:
      value = self.entity_description.get_value(self.coordinator.data)
      if isinstance(value, time):
        return value

      hour, minute = map(int, value.split(':'))
      return time(hour=hour, minute=minute)

    return None

  async def async_set_value(self, value: time) -> None:
    """
    Set the value of the time entity.

    :param value: The new value to set.
    """
    if self.entity_description.set_value:
      time_string = value.strftime('%H:%M')
      await self.entity_description.set_value(self.pod, time_string)


class OneOffAlarmTime(CoordinatorEntity[FreeSleepCoordinator], TimeEntity):
  """The time of day a side's one-time alarm rings."""

  _attr_has_entity_name = True
  _attr_name = 'One-time alarm time'
  _attr_translation_key = 'one_off_alarm_time'
  _attr_icon = 'mdi:alarm'

  def __init__(self, coordinator: FreeSleepCoordinator, side: Side) -> None:
    """Initialize the one-time alarm time of a side."""
    super().__init__(coordinator)

    self.side = side
    self._attr_unique_id = f'{side.id}_one_off_alarm_time'

  @property
  def device_info(self) -> dict:
    """Return device information for the side this time belongs to."""
    return self.side.device_info

  @property
  def available(self) -> bool:
    """Return whether the One-time alarm feature is on."""
    return super().available and one_off_alarms_on(self.coordinator.data)

  @property
  def native_value(self) -> time | None:
    """Return the stored time of day in the Pod's time zone, if any."""
    at = self.side.one_off_alarm_at()
    return None if at is None else at.astimezone(self.side.zone).time()

  async def async_set_value(self, value: time) -> None:
    """Set the time of day the alarm rings."""
    await self.side.set_one_off_alarm_time(value)
