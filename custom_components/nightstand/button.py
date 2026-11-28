"""
Button platform for Free Sleep Pod integration.

This module is loaded automatically by Home Assistant to set up button entities
for the Free Sleep Pod integration.
"""

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any

from homeassistant.components.button import (
  ButtonDeviceClass,
  ButtonEntity,
  ButtonEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import (
  CoordinatorEntity,
  DataUpdateCoordinator,
)

from .constants import DOMAIN
from .pod import Pod, Side
from .utils import one_off_alarms_on


@dataclass(frozen=True)
class FreeSleepButtonDescription(ButtonEntityDescription):
  """A class that describes Free Sleep Pod button entities."""

  name: str

  handle: Callable[[Pod], Awaitable[None]] | None = None
  """
  A callable that handles the button press action.

  :param pod: The Free Sleep Pod instance.
  :return: An awaitable that performs the action.
  """


POD_BUTTONS: tuple[FreeSleepButtonDescription, ...] = (
  FreeSleepButtonDescription(
    name='Prime now',
    key='prime',
    translation_key='prime',
    icon='mdi:water-pump',
    entity_category=EntityCategory.CONFIG,
    handle=lambda pod: pod.prime(),
  ),
  FreeSleepButtonDescription(
    name='Restart',
    key='restart',
    translation_key='restart',
    device_class=ButtonDeviceClass.RESTART,
    entity_category=EntityCategory.CONFIG,
    handle=lambda pod: pod.reboot(),
  ),
)


@dataclass(frozen=True)
class FreeSleepSideButtonDescription(ButtonEntityDescription):
  """A class that describes Free Sleep Pod side button entities."""

  name: str

  handle: Callable[[Side], Awaitable[None]] | None = None
  is_available: Callable[[Mapping[str, Any]], bool] | None = None


SIDE_BUTTONS: tuple[FreeSleepSideButtonDescription, ...] = (
  FreeSleepSideButtonDescription(
    name='Stop alarm',
    key='stop_alarm',
    translation_key='stop_alarm',
    icon='mdi:alarm-off',
    handle=lambda side: side.stop_alarm(),
  ),
  FreeSleepSideButtonDescription(
    name='Snooze alarm',
    key='snooze_alarm',
    translation_key='snooze_alarm',
    icon='mdi:alarm-snooze',
    handle=lambda side: side.snooze_alarm(),
  ),
  FreeSleepSideButtonDescription(
    name='Clear one-time alarm',
    key='clear_one_off_alarm',
    translation_key='clear_one_off_alarm',
    icon='mdi:alarm-off',
    handle=lambda side: side.set_one_off_alarm(None),
    is_available=one_off_alarms_on,
  ),
)


async def async_setup_entry(
  hass: HomeAssistant,
  entry: ConfigEntry,
  async_add_entities: AddEntitiesCallback,
) -> None:
  """
  Set up button entities for the Free Sleep pod.

  :param hass: The Home Assistant instance.
  :param entry: The configuration entry.
  :param async_add_entities: Callback to add entities.
  """
  pod, coordinator = hass.data[DOMAIN][entry.entry_id]
  buttons = [
    FreeSleepButton(coordinator, pod, description)
    for description in POD_BUTTONS
  ]
  buttons += [
    FreeSleepSideButton(coordinator, pod, side, description)
    for side in pod.sides
    for description in SIDE_BUTTONS
  ]

  async_add_entities(buttons, update_before_add=True)


class FreeSleepButton(CoordinatorEntity, ButtonEntity):
  """A class that represents a button for a Free Sleep Pod."""

  entity_description: FreeSleepButtonDescription

  _attr_has_entity_name = True

  def __init__(
    self,
    coordinator: DataUpdateCoordinator,
    pod: Pod,
    description: FreeSleepButtonDescription,
  ) -> None:
    """
    Initialize the Free Sleep button entity.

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

  async def async_press(self) -> None:
    """Handle the button press action."""
    if self.entity_description.handle:
      await self.entity_description.handle(self.pod)


class FreeSleepSideButton(CoordinatorEntity, ButtonEntity):
  """A class that represents a button for a Free Sleep Pod side."""

  entity_description: FreeSleepSideButtonDescription

  _attr_has_entity_name = True

  def __init__(
    self,
    coordinator: DataUpdateCoordinator,
    pod: Pod,
    side: Side,
    description: FreeSleepSideButtonDescription,
  ) -> None:
    """
    Initialize the Free Sleep side button entity.

    :param coordinator: The data update coordinator.
    :param pod: The Free Sleep Pod instance.
    :param side: The side of the pod.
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
    """Return device information for the side this button belongs to."""
    return self.side.device_info

  @property
  def available(self) -> bool:
    """Return whether the feature behind this button is on."""
    is_available = self.entity_description.is_available
    return super().available and (
      is_available is None or is_available(self.coordinator.data)
    )

  async def async_press(self) -> None:
    """Handle the button press action."""
    if self.entity_description.handle:
      await self.entity_description.handle(self.side)
