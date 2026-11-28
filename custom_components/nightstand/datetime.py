"""Datetime platform for the Nightstand integration."""

from datetime import datetime

from homeassistant.components.datetime import DateTimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .constants import DOMAIN
from .coordinator import FreeSleepCoordinator
from .pod import Side
from .utils import one_off_alarms_on


async def async_setup_entry(
  hass: HomeAssistant,
  entry: ConfigEntry,
  async_add_entities: AddEntitiesCallback,
) -> None:
  """Set up a one-time alarm entity for each side."""
  pod, coordinator = hass.data[DOMAIN][entry.entry_id]
  async_add_entities(
    [OneOffAlarm(coordinator, side) for side in pod.sides],
    update_before_add=True,
  )


class OneOffAlarm(CoordinatorEntity[FreeSleepCoordinator], DateTimeEntity):
  """A side's one-time alarm."""

  _attr_has_entity_name = True
  _attr_name = 'One-time alarm'
  _attr_translation_key = 'one_off_alarm'
  _attr_icon = 'mdi:alarm'

  def __init__(self, coordinator: FreeSleepCoordinator, side: Side) -> None:
    """Initialize the one-time alarm of a side."""
    super().__init__(coordinator)

    self.side = side
    self._attr_unique_id = f'{side.id}_one_off_alarm'

  @property
  def device_info(self) -> dict:
    """Return device information for the side this alarm belongs to."""
    return self.side.device_info

  @property
  def available(self) -> bool:
    """Return whether the One-time alarm feature is on."""
    return super().available and one_off_alarms_on(self.coordinator.data)

  @property
  def native_value(self) -> datetime | None:
    """Return when the alarm rings, if it is on and still ahead."""
    alarm = self.coordinator.data['settings'][self.side.type].get(
      'oneOffAlarm', {}
    )
    at = dt_util.parse_datetime(alarm.get('fireAt') or '')
    if not alarm.get('enabled') or at is None or at <= dt_util.utcnow():
      return None
    return at

  async def async_set_value(self, value: datetime) -> None:
    """Set the alarm to ring at a time."""
    await self.side.set_one_off_alarm(value)
