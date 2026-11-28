"""
Switch platform for Free Sleep Pod integration.

This module is loaded automatically by Home Assistant to set up switch entities
for the Free Sleep Pod integration.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from homeassistant.components.switch import (
  SwitchDeviceClass,
  SwitchEntity,
  SwitchEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import (
  CoordinatorEntity,
  DataUpdateCoordinator,
)
from homeassistant.util import dt as dt_util

from . import FreeSleepCoordinator
from .constants import DOMAIN
from .pod import Pod, Side
from .utils import is_one_off_alarm_set, is_schedule_paused, one_off_alarms_on


class SetValueFunction(Protocol):
  """Set value function protocol."""

  async def __call__(self, pod: Pod, value: bool) -> None:
    """
    Set the value for the pod.

    :param pod: The Free Sleep Pod instance.
    :param value: The value to set.
    :return: An awaitable that performs the action.
    """
    ...


@dataclass(frozen=True)
class FreeSleepSwitchDescription(SwitchEntityDescription):
  """A class that describes Free Sleep Pod switch entities."""

  name: str
  on_icon: str | None = None
  off_icon: str | None = None

  get_value: Callable[[dict[str, Any]], bool] | None = None
  set_value: SetValueFunction | None = None
  is_available: Callable[[Mapping[str, Any]], bool] | None = None


class SetSideValueFunction(Protocol):
  """Set value function protocol."""

  async def __call__(self, pod: Pod, side: Side, value: bool) -> None:
    """
    Set the value for the given side of the pod.

    :param pod: The Free Sleep Pod instance.
    :param side: The side of the pod.
    :param value: The value to set.
    :return: An awaitable that performs the action.
    """
    ...


@dataclass(frozen=True)
class FreeSleepSideSwitchDescription(FreeSleepSwitchDescription):
  """A class that describes Free Sleep Pod side switch entities."""

  set_value: SetSideValueFunction | None = None


POD_SWITCHES: tuple[FreeSleepSwitchDescription, ...] = (
  FreeSleepSwitchDescription(
    name='Prime daily',
    entity_category=EntityCategory.CONFIG,
    key='prime_daily',
    translation_key='prime_daily',
    device_class=SwitchDeviceClass.SWITCH,
    on_icon='mdi:water-sync',
    off_icon='mdi:water-off',
    get_value=lambda data: data['settings']['primePodDaily']['enabled'],
    set_value=lambda pod, value: pod.set_prime_daily(value),
  ),
  FreeSleepSwitchDescription(
    name='Restart before priming',
    key='restart_before_priming',
    translation_key='restart_before_priming',
    entity_category=EntityCategory.CONFIG,
    device_class=SwitchDeviceClass.SWITCH,
    on_icon='mdi:restart',
    off_icon='mdi:restart-off',
    get_value=lambda data: data['settings']['rebootDaily'],
    set_value=lambda pod, value: pod.set_reboot_daily(value),
    is_available=lambda data: data['settings']['primePodDaily']['enabled'],
  ),
)

POD_SIDE_SWITCHES: tuple[FreeSleepSideSwitchDescription, ...] = (
  FreeSleepSideSwitchDescription(
    name='Away mode',
    key='away_mode',
    translation_key='away_mode',
    device_class=SwitchDeviceClass.SWITCH,
    on_icon='mdi:home-outline',
    off_icon='mdi:home',
    get_value=lambda data: data['settings']['awayMode'],
    set_value=lambda pod, side, value: side.set_away_mode(value),  # noqa: ARG005
  ),
  FreeSleepSideSwitchDescription(
    name='Pause schedule',
    key='pause_schedule',
    translation_key='pause_schedule',
    device_class=SwitchDeviceClass.SWITCH,
    on_icon='mdi:calendar-remove',
    off_icon='mdi:calendar-check',
    get_value=lambda data: is_schedule_paused(
      data['settings'].get('scheduleOverrides', {}).get('pause'),
      dt_util.utcnow(),
    ),
    set_value=lambda pod, side, value: side.set_schedule_pause(value),  # noqa: ARG005
  ),
  FreeSleepSideSwitchDescription(
    name='One-time alarm',
    key='one_off_alarm',
    translation_key='one_off_alarm',
    device_class=SwitchDeviceClass.SWITCH,
    icon='mdi:alarm-plus',
    get_value=lambda data: is_one_off_alarm_set(
      data['settings'].get('oneOffAlarm'), dt_util.utcnow()
    ),
    set_value=lambda pod, side, value: side.set_one_off_alarm(value),  # noqa: ARG005
    is_available=one_off_alarms_on,
  ),
)


async def async_setup_entry(
  hass: HomeAssistant,
  entry: ConfigEntry,
  async_add_entities: AddEntitiesCallback,
) -> None:
  """
  Set up switch entities for the Free Sleep Pod.

  :param hass: The Home Assistant instance.
  :param entry: The configuration entry.
  :param async_add_entities: Callback to add entities.
  """
  pod, coordinator = hass.data[DOMAIN][entry.entry_id]

  switches = [
    FreeSleepSwitch(coordinator, pod, description)
    for description in POD_SWITCHES
  ]

  async_add_entities(switches)

  for side in pod.sides:
    side_switches = [
      FreeSleepSideSwitch(coordinator, pod, side, description)
      for description in POD_SIDE_SWITCHES
    ]

    async_add_entities(side_switches)


class FreeSleepSwitch(CoordinatorEntity, SwitchEntity):
  """A class that represents a switch for a Free Sleep Pod."""

  entity_description: FreeSleepSwitchDescription

  _attr_has_entity_name = True

  def __init__(
    self,
    coordinator: DataUpdateCoordinator,
    pod: Pod,
    description: FreeSleepSwitchDescription,
  ) -> None:
    """
    Initialize the Free Sleep Pod switch entity.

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
  def available(self) -> bool:
    """Return whether the setting behind this switch applies."""
    is_available = self.entity_description.is_available
    return super().available and (
      is_available is None or is_available(self.coordinator.data)
    )

  @property
  def is_on(self) -> bool:
    """Get whether the switch is on."""
    if self.entity_description.get_value:
      return self.entity_description.get_value(self.coordinator.data)

    return False

  @property
  def icon(self) -> str | None:
    """
    Get the icon for the switch entity based on its state.

    :return: The icon string.
    """
    if self.is_on and self.entity_description.on_icon:
      return self.entity_description.on_icon
    if not self.is_on and self.entity_description.off_icon:
      return self.entity_description.off_icon
    return super().icon

  async def async_turn_on(self, **_kwargs: dict) -> None:
    """Handle the switch turn on action."""
    if self.entity_description.set_value:
      await self.entity_description.set_value(self.pod, value=True)

  async def async_turn_off(self, **_kwargs: dict) -> None:
    """Handle the switch turn off action."""
    if self.entity_description.set_value:
      await self.entity_description.set_value(self.pod, value=False)


class FreeSleepSideSwitch(
  CoordinatorEntity[FreeSleepCoordinator], SwitchEntity
):
  """A class that represents a switch for a Free Sleep Pod side."""

  entity_description: FreeSleepSwitchDescription

  _attr_has_entity_name = True

  def __init__(
    self,
    coordinator: FreeSleepCoordinator,
    pod: Pod,
    side: Side,
    description: FreeSleepSwitchDescription,
  ) -> None:
    """
    Initialize the Free Sleep Pod switch entity.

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
    """Return whether the feature behind this switch is on."""
    is_available = self.entity_description.is_available
    return super().available and (
      is_available is None or is_available(self.coordinator.data)
    )

  @property
  def is_on(self) -> bool:
    """Get whether the switch is on."""
    if self.entity_description.get_value:
      return self.entity_description.get_value(
        self.side.get_side_data(self.coordinator.data)
      )

    return False

  @property
  def icon(self) -> str | None:
    """
    Get the icon for the switch entity based on its state.

    :return: The icon string.
    """
    if self.is_on and self.entity_description.on_icon:
      return self.entity_description.on_icon
    if not self.is_on and self.entity_description.off_icon:
      return self.entity_description.off_icon
    return super().icon

  async def async_turn_on(self, **_kwargs: dict) -> None:
    """Handle the switch turn on action."""
    if self.entity_description.set_value:
      await self.entity_description.set_value(self.pod, self.side, value=True)

  async def async_turn_off(self, **_kwargs: dict) -> None:
    """Handle the switch turn off action."""
    if self.entity_description.set_value:
      await self.entity_description.set_value(self.pod, self.side, value=False)
