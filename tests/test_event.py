"""Tests for the tap and cover button event entities."""

from collections.abc import Generator
from typing import Any
from unittest.mock import patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import entity_registry, translation
from pytest_homeassistant.common import MockConfigEntry
from syrupy import SnapshotAssertion

from custom_components.nightstand.constants import DOMAIN
from custom_components.nightstand.event import SIDE_EVENTS
from tests.fake_pod import FakePod
from tests.helpers import Json
from tests.test_websocket import coordinator_of


@pytest.fixture
def mock_device_status(
  mock_device_status: dict[str, Any], request: pytest.FixtureRequest
) -> dict[str, Any]:
  """Use a Pod 5 cover unless a test overrides the device status."""
  mock_device_status.update(
    getattr(request, 'param', {'coverVersion': 'Pod 5'})
  )
  return mock_device_status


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
        'event_types': {
          str(key): value for key, value in (entry.capabilities or {}).items()
        },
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
  """A button frame fires Cover buttons with its clicks only."""
  await fake_pod.push(
    'button',
    {'side': 'right', 'button': 'top', 'clicks': 2, 'source': 'record'},
  )
  await fake_pod.settle()

  state = hass.states.get('event.pod_4_right_side_cover_buttons')
  taps = hass.states.get('event.pod_4_right_side_taps')
  assert state is not None
  assert taps is not None
  assert state.attributes['event_type'] == 'plus'
  assert state.attributes['clicks'] == 2
  assert 'source' not in state.attributes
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


def fired(hass: HomeAssistant) -> str:
  """Return the state of the left cover buttons event."""
  state = hass.states.get('event.pod_4_left_side_cover_buttons')
  assert state is not None
  return state.state


@pytest.fixture
def left_fired(hass: HomeAssistant) -> list[str]:
  """Collect each event the left cover buttons fires; timestamps can repeat."""
  fired_types: list[str] = []

  def _changed(event: Event) -> None:
    state = event.data['new_state']
    if (
      event.data['entity_id'] == 'event.pod_4_left_side_cover_buttons'
      and state is not None
      and state.attributes.get('event_type')
    ):
      fired_types.append(state.attributes['event_type'])

  hass.bus.async_listen('state_changed', _changed)
  return fired_types


@pytest.mark.usefixtures('pushed_integration')
async def test_log_echo_of_record_fires_once(
  fake_pod: FakePod, clock: list[float], left_fired: list[str]
) -> None:
  """A log frame within 30 s of the record frame for that button is dropped."""
  await press(fake_pod, 'record')
  clock[0] += 20
  await press(fake_pod, 'log')
  assert left_fired == ['plus']


@pytest.mark.usefixtures('pushed_integration', 'clock')
async def test_log_alone_fires(hass: HomeAssistant, fake_pod: FakePod) -> None:
  """A log frame with no recent record frame fires."""
  await press(fake_pod, 'log')
  assert fired(hass) != 'unknown'


@pytest.mark.usefixtures('pushed_integration')
async def test_log_after_window_fires(
  fake_pod: FakePod,
  clock: list[float],
  left_fired: list[str],
  freezer: FrozenDateTimeFactory,
) -> None:
  """A log frame 31 s after the record frame fires."""
  await press(fake_pod, 'record')
  clock[0] += 31
  freezer.tick(31)
  await press(fake_pod, 'log')
  assert left_fired == ['plus', 'plus']


@pytest.mark.usefixtures('pushed_integration')
async def test_record_after_its_log_fires_once(
  fake_pod: FakePod,
  clock: list[float],
  left_fired: list[str],
  freezer: FrozenDateTimeFactory,
) -> None:
  """A record frame that arrives after the log frame of its press is dropped."""
  await press(fake_pod, 'log')
  clock[0] += 20
  await press(fake_pod, 'record')
  assert left_fired == ['plus']
  clock[0] += 1
  freezer.tick(21)
  await press(fake_pod, 'record')
  assert left_fired == ['plus', 'plus']


async def test_events_unavailable_while_the_pod_is_down(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """Taps go unavailable with the rest of the Pod when a poll fails."""
  fake_pod.errors['/api/deviceStatus'] = 503
  await coordinator_of(hass).async_refresh()
  await hass.async_block_till_done()

  state = hass.states.get('event.pod_4_left_side_taps')
  assert state is not None
  assert state.state == 'unavailable'


@pytest.mark.parametrize(
  ('mock_device_status', 'expected'),
  [
    ({'hubVersion': 'Pod 4', 'coverVersion': 'Pod 4'}, 2),
    ({'hubVersion': 'Pod 4', 'coverVersion': 'Pod 5'}, 4),
    ({'hubVersion': 'Pod 5', 'coverVersion': 'Version not found'}, 4),
  ],
  indirect=['mock_device_status'],
)
async def test_cover_buttons_only_with_buttons(
  hass: HomeAssistant, integration: MockConfigEntry, expected: int
) -> None:
  """Cover buttons is added only on a Pod with a Pod 5 cover or hub."""
  registry = entity_registry.async_get(hass)
  events = [
    entry
    for entry in registry.entities.values()
    if entry.config_entry_id == integration.entry_id and entry.domain == 'event'
  ]

  assert len(events) == expected


async def test_event_types_translated(hass: HomeAssistant) -> None:
  """Every event type has an English name."""
  translations = await translation.async_get_translations(
    hass, 'en', 'entity', [DOMAIN]
  )

  for description in SIDE_EVENTS:
    for event_type in description.event_types or []:
      key = (
        f'component.{DOMAIN}.entity.event.{description.translation_key}'
        f'.state_attributes.event_type.state.{event_type}'
      )
      assert key in translations


POD_5 = {'hubVersion': 'Pod 5', 'coverVersion': 'Pod 5'}
POD_5_BUTTONS = 'event.pod_5_left_side_cover_buttons'


@pytest.fixture
def presses(hass: HomeAssistant) -> list[str]:
  """Collect the event types the left Cover buttons fires."""
  fired_types: list[str] = []

  def _changed(event: Event) -> None:
    state = event.data['new_state']
    if (
      event.data['entity_id'] == POD_5_BUTTONS
      and state is not None
      and state.state != 'unavailable'
    ):
      fired_types.append(state.attributes['event_type'])

  hass.bus.async_listen('state_changed', _changed)
  return fired_types


@pytest.mark.parametrize('mock_device_status', [POD_5], indirect=True)
@pytest.mark.usefixtures('pushed_integration', 'clock')
async def test_pod_5_taps_fire_cover_buttons(
  fake_pod: FakePod, presses: list[str], freezer: FrozenDateTimeFactory
) -> None:
  """On a Pod 5 hub and cover, triple and double taps are plus and minus."""
  for gesture in ('tripleTap', 'doubleTap', 'quadTap'):
    await fake_pod.push('tap', {'side': 'left', 'gesture': gesture})
    await fake_pod.settle()
    freezer.tick(2)

  assert presses == ['plus', 'minus']


@pytest.mark.parametrize('mock_device_status', [POD_5], indirect=True)
@pytest.mark.usefixtures('pushed_integration')
@pytest.mark.parametrize('first', ['tap', 'record'])
async def test_pod_5_tap_and_record_fire_once(
  fake_pod: FakePod, presses: list[str], clock: list[float], first: str
) -> None:
  """A tap and the record of the same press fire once, in either order."""
  frames: dict[str, tuple[str, Json]] = {
    'tap': ('tap', {'side': 'left', 'gesture': 'tripleTap'}),
    'record': (
      'button',
      {'side': 'left', 'button': 'top', 'clicks': 1, 'source': 'record'},
    ),
  }
  for name in (first, *(set(frames) - {first})):
    await fake_pod.push(*frames[name])
    await fake_pod.settle()
    clock[0] += 5

  assert presses == ['plus']


@pytest.mark.parametrize('mock_device_status', [POD_5], indirect=True)
async def test_pod_5_has_no_taps_entity(
  hass: HomeAssistant, integration: MockConfigEntry
) -> None:
  """A Pod 5 hub and cover gets Cover buttons and no Taps."""
  registry = entity_registry.async_get(hass)
  keys = {
    entry.unique_id.removeprefix(f'{integration.entry_id}_')
    for entry in registry.entities.values()
    if entry.config_entry_id == integration.entry_id and entry.domain == 'event'
  }

  assert keys == {'left_cover_buttons', 'right_cover_buttons'}
