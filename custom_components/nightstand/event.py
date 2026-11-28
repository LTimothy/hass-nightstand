"""
Event platform for the Nightstand integration.

This module is loaded automatically by Home Assistant to set up the tap and
cover button event entities for each side of the Pod.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from math import inf
from time import monotonic
from typing import Any

from homeassistant.components.event import (
  EventDeviceClass,
  EventEntity,
  EventEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .constants import (
  BUTTON_EVENT_TYPES,
  DOMAIN,
  LOG_ECHO_S,
  TAP_BUTTONS,
  TAP_EVENT_TYPES,
)
from .coordinator import FreeSleepCoordinator
from .pod import Side


@dataclass(frozen=True)
class FreeSleepEventDescription(EventEntityDescription):
  """A class that describes Free Sleep Pod side event entities."""

  name: str = ''
  channel: str = ''
  payload_key: str = ''
  type_map: Mapping[str, str] = field(default_factory=dict)
  attributes: tuple[str, ...] = ()


SIDE_EVENTS: tuple[FreeSleepEventDescription, ...] = (
  FreeSleepEventDescription(
    name='Taps',
    key='taps',
    translation_key='taps',
    device_class=EventDeviceClass.BUTTON,
    event_types=list(TAP_EVENT_TYPES.values()),
    channel='tap',
    payload_key='gesture',
    type_map=TAP_EVENT_TYPES,
  ),
  FreeSleepEventDescription(
    name='Cover buttons',
    key='cover_buttons',
    translation_key='cover_buttons',
    device_class=EventDeviceClass.BUTTON,
    event_types=list(BUTTON_EVENT_TYPES.values()),
    channel='button',
    payload_key='button',
    type_map=BUTTON_EVENT_TYPES,
    attributes=('clicks',),
  ),
)


async def async_setup_entry(
  hass: HomeAssistant,
  entry: ConfigEntry,
  async_add_entities: AddEntitiesCallback,
) -> None:
  """
  Set up event entities for each side of the Pod.

  :param hass: The Home Assistant instance.
  :param entry: The configuration entry.
  :param async_add_entities: Callback to add entities.
  """
  pod, coordinator = hass.data[DOMAIN][entry.entry_id]
  status = coordinator.data['status']
  versions = (status.get('coverVersion'), status.get('hubVersion'))
  # Only a Pod 5 cover or hub sends button frames.
  has_buttons = 'Pod 5' in versions
  taps_are_buttons = versions == ('Pod 5', 'Pod 5')

  async_add_entities(
    FreeSleepSideEvent(
      coordinator, side, description, taps_are_buttons=taps_are_buttons
    )
    for side in pod.sides
    for description in SIDE_EVENTS
    if (has_buttons or description.key != 'cover_buttons')
    and not (taps_are_buttons and description.key == 'taps')
  )


class FreeSleepSideEvent(CoordinatorEntity[FreeSleepCoordinator], EventEntity):
  """An event entity fed by tap or button frames for one side."""

  entity_description: FreeSleepEventDescription

  _attr_has_entity_name = True

  def __init__(
    self,
    coordinator: FreeSleepCoordinator,
    side: Side,
    description: FreeSleepEventDescription,
    *,
    taps_are_buttons: bool = False,
  ) -> None:
    """
    Initialize the event entity.

    :param coordinator: The coordinator that receives the frames.
    :param side: The side of the pod.
    :param description: The entity description.
    :param taps_are_buttons: Whether tap frames are plus and minus presses.
    """
    super().__init__(coordinator)
    self.side = side
    self.taps_are_buttons = taps_are_buttons
    self.entity_description = description
    self._attr_name = description.name
    self._attr_unique_id = f'{side.id}_{description.key}'
    self._recorded_at: dict[str, float] = {}
    self._logged_at: dict[str, float] = {}

  @property
  def device_info(self) -> dict:
    """Return device information for the side this event belongs to."""
    return self.side.device_info

  async def async_added_to_hass(self) -> None:
    """Subscribe to frames once the entity is added."""
    await super().async_added_to_hass()
    self.async_on_remove(self.coordinator.subscribe_events(self._handle_frame))

  @callback
  def _handle_frame(self, channel: str, payload: dict[str, Any]) -> None:
    """Fire an event for a frame that belongs to this entity."""
    description = self.entity_description
    if channel == 'tap' and self.taps_are_buttons:
      gesture = payload.get('gesture')
      button = TAP_BUTTONS.get(gesture) if isinstance(gesture, str) else None
      # As a log frame, so the record frame of the same press is dropped.
      channel = 'button'
      payload = {'side': payload.get('side'), 'button': button, 'source': 'log'}
    if channel != description.channel or payload.get('side') != self.side.type:
      return

    value = payload.get(description.payload_key)
    event_type = (
      description.type_map.get(value) if isinstance(value, str) else None
    )
    if event_type is None:
      return

    # A press can arrive twice, from its record and from the log, in either
    # order. Drop the second copy within the echo window.
    now = monotonic()
    source = payload.get('source')
    if source == 'record':
      if now - self._logged_at.pop(event_type, -inf) < LOG_ECHO_S:
        return
      self._recorded_at[event_type] = now
    elif source == 'log':
      if now - self._recorded_at.get(event_type, -inf) < LOG_ECHO_S:
        return
      self._logged_at[event_type] = now

    self._trigger_event(
      event_type,
      {key: payload[key] for key in description.attributes if key in payload},
    )
    self.async_write_ha_state()
