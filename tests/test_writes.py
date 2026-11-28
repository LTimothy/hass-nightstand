"""Tests that writes and setup skip extra full refreshes."""

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant.common import MockConfigEntry

from tests.fake_pod import FakePod
from tests.test_websocket import SETTINGS, STATUS, tick


async def test_setup_polls_once_after_hello(
  hass: HomeAssistant,  # noqa: ARG001
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """Adding the entities does not poll again on top of the two refreshes."""
  # The first refresh, then the one after the hello.
  assert fake_pod.gets.count(SETTINGS) == 2


@pytest.mark.parametrize(
  ('domain', 'service', 'data', 'entity_id', 'attribute', 'shown'),
  [
    (
      'climate',
      'set_temperature',
      {'temperature': 90},
      'climate.pod_4_left_side_temperature',
      'temperature',
      90,
    ),
    (
      'number',
      'set_value',
      {'value': 40},
      'number.pod_4_led_brightness',
      None,
      '40',
    ),
    (
      'time',
      'set_value',
      {'time': '06:30'},
      'time.pod_4_prime_time',
      None,
      '06:30:00',
    ),
  ],
)
async def test_write_shows_value_without_refresh(  # noqa: PLR0913
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
  domain: str,
  service: str,
  data: dict[str, Any],
  entity_id: str,
  attribute: str | None,
  shown: Any,  # noqa: ANN401
) -> None:
  """A write shows the new value at once and fetches nothing."""
  hass.config.units = US_CUSTOMARY_SYSTEM
  gets = len(fake_pod.gets)

  await hass.services.async_call(
    domain, service, {'entity_id': entity_id, **data}, blocking=True
  )
  await hass.async_block_till_done()

  state = hass.states.get(entity_id)
  assert state is not None
  assert (state.attributes[attribute] if attribute else state.state) == shown
  assert len(fake_pod.gets) == gets
  assert len(fake_pod.posts) == 1


async def test_next_poll_corrects_write(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """The next poll replaces the optimistic value with the Pod's."""
  hass.config.units = US_CUSTOMARY_SYSTEM
  entity_id = 'climate.pod_4_left_side_temperature'
  stored = fake_pod.rest[STATUS]['left']['targetTemperatureF']

  await hass.services.async_call(
    'climate',
    'set_temperature',
    {'entity_id': entity_id, 'temperature': stored + 5},
    blocking=True,
  )
  await tick(hass, fake_pod, 31)

  state = hass.states.get(entity_id)
  assert state is not None
  assert state.attributes['temperature'] == stored
