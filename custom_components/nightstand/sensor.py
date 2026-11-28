"""
Switch platform for Free Sleep Pod integration.

This module is loaded automatically by Home Assistant to set up sensor entities
for the Free Sleep Pod integration.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
  SensorDeviceClass,
  SensorEntity,
  SensorEntityDescription,
  SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.helpers.update_coordinator import (
  CoordinatorEntity,
)
from homeassistant.util import dt as dt_util

from . import FreeSleepCoordinator
from .constants import DOMAIN
from .coordinator import PodState
from .pod import Pod, Side


@dataclass(frozen=True)
class FreeSleepSensorDescription(SensorEntityDescription):
  """A class that describes Free Sleep Pod sensor entities."""

  name: str
  state_class: SensorStateClass | None = None
  requires_presence: bool = False

  get_value: Callable[[dict[str, Any]], Any] | None = None
  get_attributes: Callable[[dict[str, Any]], dict[str, Any] | None] | None = (
    None
  )
  is_available: Callable[[PodState], bool] | None = None


POD_SENSORS: tuple[FreeSleepSensorDescription, ...] = (
  FreeSleepSensorDescription(
    name='Version',
    entity_category=EntityCategory.DIAGNOSTIC,
    key='version',
    translation_key='version',
    icon='mdi:information',
    get_value=lambda data: data['status']['freeSleep']['version'],
  ),
  FreeSleepSensorDescription(
    name='Room temperature',
    key='room_temperature',
    translation_key='room_temperature',
    device_class=SensorDeviceClass.TEMPERATURE,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    state_class=SensorStateClass.MEASUREMENT,
    get_value=lambda data: (data['status'].get('sensorTemps') or {}).get(
      'ambientC'
    ),
  ),
)

POD_SIDE_SENSORS: tuple[FreeSleepSensorDescription, ...] = (
  FreeSleepSensorDescription(
    name='Heart rate',
    key='heart_rate',
    translation_key='heart_rate',
    native_unit_of_measurement='bpm',
    state_class=SensorStateClass.MEASUREMENT,
    icon='mdi:heart-pulse',
    requires_presence=True,
    get_value=lambda data: data['vitals']['avgHeartRate'],
  ),
  FreeSleepSensorDescription(
    name='Breathing rate',
    key='breathing_rate',
    translation_key='breathing_rate',
    entity_registry_enabled_default=False,
    native_unit_of_measurement='breaths/min',
    state_class=SensorStateClass.MEASUREMENT,
    icon='mdi:lungs',
    requires_presence=True,
    get_value=lambda data: data['vitals']['avgBreathingRate'],
  ),
  FreeSleepSensorDescription(
    name='Bed temperature',
    key='bed_temperature',
    translation_key='bed_temperature',
    device_class=SensorDeviceClass.TEMPERATURE,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    state_class=SensorStateClass.MEASUREMENT,
    get_value=lambda data: data['bed_temperature'],
  ),
  FreeSleepSensorDescription(
    name='Sleep score',
    key='sleep_score',
    translation_key='sleep_score',
    entity_registry_enabled_default=False,
    state_class=SensorStateClass.MEASUREMENT,
    icon='mdi:sleep',
    get_value=lambda data: data['sleep_score'],
  ),
  FreeSleepSensorDescription(
    name='Got into bed',
    key='entered_bed',
    translation_key='entered_bed',
    entity_registry_enabled_default=False,
    device_class=SensorDeviceClass.TIMESTAMP,
    icon='mdi:bed',
    get_value=lambda data: (
      dt_util.parse_datetime(data['sleep_record']['entered_bed_at'])
      if data['sleep_record']
      else None
    ),
  ),
  FreeSleepSensorDescription(
    name='Got out of bed',
    key='left_bed',
    translation_key='left_bed',
    entity_registry_enabled_default=False,
    device_class=SensorDeviceClass.TIMESTAMP,
    icon='mdi:bed-empty',
    get_value=lambda data: (
      dt_util.parse_datetime(data['sleep_record']['left_bed_at'])
      if data['sleep_record']
      else None
    ),
  ),
  FreeSleepSensorDescription(
    name='Next alarm',
    key='next_alarm',
    translation_key='next_alarm',
    device_class=SensorDeviceClass.TIMESTAMP,
    icon='mdi:alarm',
    get_value=lambda data: (
      dt_util.parse_datetime(data['next_alarm']['at'])
      if data['next_alarm']
      else None
    ),
    is_available=lambda data: data['next_alarm'] is not None,
  ),
  FreeSleepSensorDescription(
    name='Missed alarm',
    key='missed_alarm',
    translation_key='missed_alarm',
    device_class=SensorDeviceClass.TIMESTAMP,
    icon='mdi:alarm-note-off',
    get_value=lambda data: (
      dt_util.parse_datetime(data['missed_alarm']['at'])
      if data['missed_alarm']
      else None
    ),
    get_attributes=lambda data: (
      {'reason': data['missed_alarm']['reason']}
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
  sensors = [
    FreeSleepSensor(coordinator, pod, description)
    for description in POD_SENSORS
  ]

  async_add_entities(sensors, update_before_add=True)

  for side in pod.sides:
    side_switches = [
      FreeSleepSideSensor(coordinator, pod, side, description)
      for description in POD_SIDE_SENSORS
    ]

    async_add_entities(side_switches, update_before_add=True)


class FreeSleepSensor(CoordinatorEntity[FreeSleepCoordinator], SensorEntity):
  """A class that represents a sensor for a Free Sleep Pod."""

  entity_description: FreeSleepSensorDescription

  _attr_has_entity_name = True

  def __init__(
    self,
    coordinator: FreeSleepCoordinator,
    pod: Pod,
    description: FreeSleepSensorDescription,
  ) -> None:
    """
    Initialize the Free Sleep Pod sensor.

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
  def native_value(self) -> StateType:
    """
    Get the native value of the sensor.

    This returns the result of the get_value function defined in the sensor
    description, if it exists.

    :return: The sensor value.
    """
    if self.entity_description.get_value:
      return self.entity_description.get_value(self.coordinator.data)

    return None


class FreeSleepSideSensor(
  CoordinatorEntity[FreeSleepCoordinator], SensorEntity
):
  """A class that represents a sensor for a Free Sleep Pod side."""

  entity_description: FreeSleepSensorDescription

  _attr_has_entity_name = True

  def __init__(
    self,
    coordinator: FreeSleepCoordinator,
    pod: Pod,
    side: Side,
    description: FreeSleepSensorDescription,
  ) -> None:
    """
    Initialize the Free Sleep Pod sensor.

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
  def available(self) -> bool:
    """Return whether the server provides this sensor's data."""
    is_available = self.entity_description.is_available
    return super().available and (
      is_available is None or is_available(self.coordinator.data)
    )

  @property
  def extra_state_attributes(self) -> dict[str, Any] | None:
    """Return the attributes from the description, if any."""
    get_attributes = self.entity_description.get_attributes
    if get_attributes is None:
      return None
    return get_attributes(self.side.get_side_data(self.coordinator.data))

  @property
  def native_value(self) -> StateType:
    """
    Get the native value of the sensor.

    This returns the result of the get_value function defined in the sensor
    description, if it exists.

    :return: The sensor value.
    """
    if self.entity_description.get_value:
      data = self.side.get_side_data(self.coordinator.data)

      if (
        self.entity_description.requires_presence
        and not self.coordinator.is_vitals_valid(self.side.type)
      ):
        return None

      # The server sends 0 for a night with no reading.
      return self.entity_description.get_value(data) or None

    return None
