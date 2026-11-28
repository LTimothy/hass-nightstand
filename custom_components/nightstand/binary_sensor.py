"""
Binary sensor platform for Free Sleep Pod integration.

This module is loaded automatically by Home Assistant to set up binary sensor
entities for the Free Sleep Pod integration.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
  BinarySensorDeviceClass,
  BinarySensorEntity,
  BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import (
  CoordinatorEntity,
)
from homeassistant.util import dt as dt_util

from . import FreeSleepCoordinator
from .constants import DOMAIN
from .pod import Pod, Side
from .utils import is_presence_fresh


@dataclass(frozen=True)
class FreeSleepBinarySensorDescription(BinarySensorEntityDescription):
  """A class that describes Free Sleep Pod binary sensor entities."""

  name: str
  device_class: BinarySensorDeviceClass
  icon_on: str | None = None
  icon_off: str | None = None

  get_value: Callable[[dict[str, Any]], bool] | None = None


POD_BINARY_SENSORS: tuple[FreeSleepBinarySensorDescription, ...] = (
  FreeSleepBinarySensorDescription(
    name='Priming',
    key='priming',
    translation_key='priming',
    device_class=BinarySensorDeviceClass.RUNNING,
    icon_on='mdi:water-pump',
    icon_off='mdi:water-pump-off',
    get_value=lambda data: data['status']['isPriming'],
  ),
  FreeSleepBinarySensorDescription(
    name='Water level',
    key='water_level',
    translation_key='water_level',
    device_class=BinarySensorDeviceClass.PROBLEM,
    icon_on='mdi:water-remove',
    icon_off='mdi:water-check',
    get_value=lambda data: data['status']['waterLevel'] != 'true',
  ),
)


@dataclass(frozen=True)
class FreeSleepSideBinarySensorDescription(BinarySensorEntityDescription):
  """A class that describes Free Sleep Pod side binary sensor entities."""

  name: str
  device_class: BinarySensorDeviceClass | None = None
  icon_on: str | None = None
  icon_off: str | None = None
  requires_biometrics: bool = False

  get_value: Callable[[dict[str, Any]], bool | None] | None = None
  get_attributes: Callable[[dict[str, Any]], dict[str, Any] | None] | None = (
    None
  )


POD_SIDE_BINARY_SENSORS: tuple[FreeSleepSideBinarySensorDescription, ...] = (
  FreeSleepSideBinarySensorDescription(
    name='Presence',
    key='bed_presence',
    translation_key='presence',
    device_class=BinarySensorDeviceClass.OCCUPANCY,
    icon_on='mdi:bed',
    icon_off='mdi:bed-empty',
    requires_biometrics=True,
    get_value=lambda data: (
      data['presence']['present']
      if is_presence_fresh(data['presence'], dt_util.utcnow())
      else None
    ),
  ),
  FreeSleepSideBinarySensorDescription(
    name='Alarm ringing',
    key='alarm_ringing',
    translation_key='alarm_ringing',
    icon='mdi:bell-ring',
    get_value=lambda data: data['status']['isAlarmVibrating'],
  ),
  FreeSleepSideBinarySensorDescription(
    name='Missed alarm',
    key='missed_alarm',
    translation_key='missed_alarm',
    device_class=BinarySensorDeviceClass.PROBLEM,
    icon='mdi:alarm-note-off',
    get_value=lambda data: data['missed_alarm'] is not None,
    get_attributes=lambda data: (
      {
        'at': dt_util.parse_datetime(data['missed_alarm']['at']),
        'reason': data['missed_alarm']['reason'],
      }
      if data['missed_alarm']
      else None
    ),
  ),
)


async def async_setup_entry(
  hass: HomeAssistant,
  entry: ConfigEntry,
  async_add_entities: AddEntitiesCallback,
) -> None:
  """
  Set up sensor entities for the Free Sleep pod.

  :param hass: The Home Assistant instance.
  :param entry: The configuration entry.
  :param async_add_entities: Callback to add entities.
  """
  pod, coordinator = hass.data[DOMAIN][entry.entry_id]
  binary_sensors = [
    FreeSleepBinarySensor(coordinator, pod, description)
    for description in POD_BINARY_SENSORS
  ]

  async_add_entities(binary_sensors)

  for side in pod.sides:
    side_binary_sensors = [
      FreeSleepSideBinarySensor(coordinator, pod, side, description)
      for description in POD_SIDE_BINARY_SENSORS
    ]

    async_add_entities(side_binary_sensors)


class FreeSleepBinarySensor(
  CoordinatorEntity[FreeSleepCoordinator], BinarySensorEntity
):
  """A class that represents a sensor for a Free Sleep Pod."""

  entity_description: FreeSleepBinarySensorDescription

  _attr_has_entity_name = True

  def __init__(
    self,
    coordinator: FreeSleepCoordinator,
    pod: Pod,
    description: FreeSleepBinarySensorDescription,
  ) -> None:
    """
    Initialize the Free Sleep binary sensor entity.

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
  def is_on(self) -> bool | None:
    """
    Get whether the binary sensor is on.

    :return: True if the sensor is on, False otherwise.
    """
    if self.entity_description.get_value:
      return self.entity_description.get_value(self.coordinator.data)

    return None

  @property
  def icon(self) -> str | None:
    """
    Get the icon for the binary sensor based on its state.

    :return: The icon string.
    """
    if self.is_on and self.entity_description.icon_on:
      return self.entity_description.icon_on
    if not self.is_on and self.entity_description.icon_off:
      return self.entity_description.icon_off
    return super().icon


class FreeSleepSideBinarySensor(
  CoordinatorEntity[FreeSleepCoordinator], BinarySensorEntity
):
  """A class that represents a binary sensor for a Free Sleep Pod side."""

  entity_description: FreeSleepSideBinarySensorDescription

  _attr_has_entity_name = True

  def __init__(
    self,
    coordinator: FreeSleepCoordinator,
    pod: Pod,
    side: Side,
    description: FreeSleepSideBinarySensorDescription,
  ) -> None:
    """
    Initialize the Free Sleep side binary sensor entity.

    :param coordinator: The data update coordinator.
    :param pod: The Free Sleep Pod instance.
    :param side: The side of the pod (left or right).
    :param description: The entity description.
    """
    super().__init__(coordinator)

    self.pod = pod
    self.side = side
    self.entity_description = description
    self._attr_name = description.name
    self._attr_unique_id = f'{side.id}_{description.key}'

  @property
  def device_info(self) -> dict:
    """
    Return device information for the Free Sleep Pod. This is used by Home
    Assistant to group entities under a single device.

    :return: A dictionary containing device information.
    """
    return self.side.device_info

  @property
  def extra_state_attributes(self) -> dict[str, Any] | None:
    """Return the attributes from the description, if any."""
    get_attributes = self.entity_description.get_attributes
    if get_attributes is None:
      return None
    return get_attributes(self.side.get_side_data(self.coordinator.data))

  @property
  def is_on(self) -> bool | None:
    """
    Get whether the binary sensor is on.

    :return: True if the sensor is on, False otherwise.
    """
    # Presence is stale while Biometrics is off.
    if (
      self.entity_description.requires_biometrics
      and not self.coordinator.data['services']['biometrics']['enabled']
    ):
      return None
    if self.entity_description.get_value:
      data = self.side.get_side_data(self.coordinator.data)
      return self.entity_description.get_value(data)

    return None

  @property
  def icon(self) -> str | None:
    """
    Get the icon for the binary sensor based on its state.

    :return: The icon string.
    """
    if self.is_on and self.entity_description.icon_on:
      return self.entity_description.icon_on
    if not self.is_on and self.entity_description.icon_off:
      return self.entity_description.icon_off
    return super().icon
