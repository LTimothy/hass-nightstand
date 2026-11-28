"""Tests for the tap and cover button event entities."""

from collections.abc import Generator
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry
from pytest_homeassistant.common import MockConfigEntry
from syrupy import SnapshotAssertion

from tests.fake_pod import FakePod


async def test_event_platform(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  snapshot: SnapshotAssertion,
) -> None:
  """Test the event platform setup."""
  registry = entity_registry.async_get(hass)

  entries = sorted(
    [
      {
        'entity_id': entry.entity_id,
        'unique_id': entry.unique_id,
        'translation_key': entry.translation_key,
        'device_class': entry.device_class,
        'original_device_class': entry.original_device_class,
        'original_name': entry.original_name,
        'entity_category': entry.entity_category,
        'disabled_by': entry.disabled_by,
        'event_types': entry.capabilities,
      }
      for entry in registry.entities.values()
      if entry.config_entry_id == integration.entry_id
      and entry.domain == 'event'
    ],
    key=lambda entry: entry['entity_id'],
  )

  assert entries == snapshot


async def test_tap_event(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """A tap frame fires the Taps event of its side only."""
  await fake_pod.push('tap', {'side': 'left', 'gesture': 'doubleTap'})
  await fake_pod.settle()

  left = hass.states.get('event.pod_4_left_side_taps')
  right = hass.states.get('event.pod_4_right_side_taps')
  assert left is not None
  assert right is not None
  assert left.attributes['event_type'] == 'double_tap'
  assert right.state == 'unknown'


async def test_button_event(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """A button frame fires Cover buttons with its clicks and source."""
  await fake_pod.push(
    'button',
    {'side': 'right', 'button': 'top', 'clicks': 2, 'source': 'record'},
  )
  await fake_pod.settle()

  state = hass.states.get('event.pod_4_right_side_cover_buttons')
  taps = hass.states.get('event.pod_4_right_side_taps')
  assert state is not None
  assert taps is not None
  assert (
    state.attributes['event_type'],
    state.attributes['clicks'],
    state.attributes['source'],
  ) == ('plus', 2, 'record')
  assert taps.state == 'unknown'


async def test_unknown_gesture_fires_nothing(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """Unmapped gestures and buttons fire no event."""
  await fake_pod.push('tap', {'side': 'left', 'gesture': 'pentaTap'})
  await fake_pod.push('tap', {'side': 'left', 'gesture': ['doubleTap']})
  await fake_pod.push(
    'button', {'side': 'left', 'button': 'side', 'clicks': 1, 'source': 'log'}
  )
  await fake_pod.settle()

  taps = hass.states.get('event.pod_4_left_side_taps')
  buttons = hass.states.get('event.pod_4_left_side_cover_buttons')
  assert taps is not None
  assert buttons is not None
  assert taps.state == 'unknown'
  assert buttons.state == 'unknown'
  assert fake_pod.opened == 1


async def test_no_event_replayed_on_reconnect(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
  fast_reconnect: None,  # noqa: ARG001
) -> None:
  """A reconnect does not fire the last event again."""
  await fake_pod.push('tap', {'side': 'left', 'gesture': 'quadTap'})
  await fake_pod.settle()
  first = hass.states.get('event.pod_4_left_side_taps')
  assert first is not None
  assert first.attributes['event_type'] == 'quad_tap'

  await fake_pod.drop()
  await fake_pod.wait_connected(2)

  after = hass.states.get('event.pod_4_left_side_taps')
  assert after is not None
  assert after.state == first.state


@pytest.fixture
def clock() -> Generator[list[float]]:
  """Control the monotonic clock the event entities read."""
  now = [1000.0]
  with patch('custom_components.nightstand.event.monotonic', lambda: now[0]):
    yield now


async def press(fake_pod: FakePod, source: str) -> None:
  """Send one left top button press from the given source."""
  await fake_pod.push(
    'button', {'side': 'left', 'button': 'top', 'clicks': 1, 'source': source}
  )
  await fake_pod.settle()


def fired(hass: HomeAssistant) -> list[Any]:
  """Return the state and source of the left cover buttons event."""
  state = hass.states.get('event.pod_4_left_side_cover_buttons')
  assert state is not None
  return [state.state, state.attributes.get('source')]


@pytest.mark.usefixtures('pushed_integration')
async def test_log_echo_of_record_fires_once(
  hass: HomeAssistant, fake_pod: FakePod, clock: list[float]
) -> None:
  """A log frame within 30 s of the record frame for that button is dropped."""
  await press(fake_pod, 'record')
  first = fired(hass)
  clock[0] += 20
  await press(fake_pod, 'log')
  assert fired(hass) == first


@pytest.mark.usefixtures('pushed_integration', 'clock')
async def test_log_alone_fires(hass: HomeAssistant, fake_pod: FakePod) -> None:
  """A log frame with no recent record frame fires."""
  await press(fake_pod, 'log')
  assert fired(hass)[1] == 'log'


@pytest.mark.usefixtures('pushed_integration')
async def test_log_after_window_fires(
  hass: HomeAssistant, fake_pod: FakePod, clock: list[float]
) -> None:
  """A log frame 31 s after the record frame fires."""
  await press(fake_pod, 'record')
  first = fired(hass)
  clock[0] += 31
  await press(fake_pod, 'log')
  assert fired(hass) != first
  assert fired(hass)[1] == 'log'
