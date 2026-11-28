"""Tests for the binary sensor platform."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry, translation
from pytest_homeassistant.common import MockConfigEntry
from syrupy import SnapshotAssertion

from custom_components.nightstand.constants import (
  DOMAIN,
)
from tests.fake_pod import FakePod


@pytest.fixture
def mock_device_status(
  mock_device_status: dict[str, Any], request: pytest.FixtureRequest
) -> dict[str, Any]:
  """Apply a test's indirect overrides to the mock device status."""
  mock_device_status.update(getattr(request, 'param', {}))
  return mock_device_status


async def test_binary_sensor_platform(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  snapshot: SnapshotAssertion,
) -> None:
  """Test the binary sensor platform setup."""
  registry = entity_registry.async_get(hass)

  # Map registry entries to a simplified dict for the snapshot
  entries = sorted(
    [
      {
        'entity_id': entry.entity_id,
        'unique_id': entry.unique_id,
        'translation_key': entry.translation_key,
        'device_class': entry.device_class,
        'original_name': entry.original_name,
        'entity_category': entry.entity_category,
        'disabled_by': entry.disabled_by,
      }
      for entry in registry.entities.values()
      if entry.config_entry_id == integration.entry_id
      and entry.domain == 'binary_sensor'
    ],
    key=lambda entry: entry['entity_id'],
  )

  assert entries == snapshot


async def test_binary_sensor_priming(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """Test `binary_sensor.pod_4_priming`."""
  binary_sensor = hass.states.get('binary_sensor.pod_4_priming')

  assert isinstance(binary_sensor, State)
  assert binary_sensor.state == 'off'
  assert binary_sensor.attributes.get('friendly_name') == 'Pod 4 Priming'
  assert binary_sensor.attributes.get('icon') == 'mdi:water-pump-off'

  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  new_data = deepcopy(coordinator.data)
  new_data['status']['isPriming'] = True

  coordinator.async_set_updated_data(new_data)
  await hass.async_block_till_done()

  binary_sensor = hass.states.get('binary_sensor.pod_4_priming')
  assert isinstance(binary_sensor, State)
  assert binary_sensor.state == 'on'
  assert binary_sensor.attributes.get('icon') == 'mdi:water-pump'


async def test_binary_sensor_water_level(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """Test `binary_sensor.pod_4_water_level`."""
  binary_sensor = hass.states.get('binary_sensor.pod_4_water_level')

  assert isinstance(binary_sensor, State)
  assert binary_sensor.state == 'off'
  assert binary_sensor.attributes.get('friendly_name') == 'Pod 4 Water level'
  assert binary_sensor.attributes.get('icon') == 'mdi:water-check'

  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  new_data = deepcopy(coordinator.data)
  new_data['status']['waterLevel'] = 'false'

  coordinator.async_set_updated_data(new_data)
  await hass.async_block_till_done()

  binary_sensor = hass.states.get('binary_sensor.pod_4_water_level')
  assert isinstance(binary_sensor, State)
  assert binary_sensor.state == 'on'
  assert binary_sensor.attributes.get('icon') == 'mdi:water-remove'


async def test_binary_sensor_side_presence(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """
  Test `binary_sensor.pod_4_left_side_presence` and
  `binary_sensor.pod_4_right_side_presence`.
  """
  left_sensor = hass.states.get('binary_sensor.pod_4_left_side_presence')
  right_sensor = hass.states.get('binary_sensor.pod_4_right_side_presence')

  assert isinstance(left_sensor, State)
  assert left_sensor.state == 'off'
  assert (
    left_sensor.attributes.get('friendly_name') == 'Pod 4 left side Presence'
  )
  assert left_sensor.attributes.get('icon') == 'mdi:bed-empty'

  assert isinstance(right_sensor, State)
  assert right_sensor.state == 'off'
  assert (
    right_sensor.attributes.get('friendly_name') == 'Pod 4 right side Presence'
  )
  assert right_sensor.attributes.get('icon') == 'mdi:bed-empty'

  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  new_data = deepcopy(coordinator.data)
  new_data['presence']['left']['present'] = True
  new_data['presence']['right']['present'] = True

  coordinator.async_set_updated_data(new_data)
  await hass.async_block_till_done()

  left_sensor = hass.states.get('binary_sensor.pod_4_left_side_presence')
  right_sensor = hass.states.get('binary_sensor.pod_4_right_side_presence')

  assert isinstance(left_sensor, State)
  assert left_sensor.state == 'on'
  assert left_sensor.attributes.get('icon') == 'mdi:bed'

  assert isinstance(right_sensor, State)
  assert right_sensor.state == 'on'
  assert right_sensor.attributes.get('icon') == 'mdi:bed'


@pytest.mark.parametrize(
  ('mock_device_status', 'state'),
  [({'waterLevel': 'true'}, 'off'), ({'waterLevel': 'false'}, 'on')],
  indirect=['mock_device_status'],
)
async def test_binary_sensor_water_level_string(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
  state: str,
) -> None:
  """The server sends the water level as the string 'true' or 'false'."""
  binary_sensor = hass.states.get('binary_sensor.pod_4_water_level')

  assert isinstance(binary_sensor, State)
  assert binary_sensor.state == state


async def test_presence_unknown_without_biometrics(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """Presence reports unknown while Biometrics is off in Nightstand."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  new_data = deepcopy(coordinator.data)
  new_data['presence']['left']['present'] = True
  new_data['services']['biometrics']['enabled'] = False

  coordinator.async_set_updated_data(new_data)
  await hass.async_block_till_done()

  sensor = hass.states.get('binary_sensor.pod_4_left_side_presence')
  assert isinstance(sensor, State)
  assert sensor.state == 'unknown'


async def test_alarm_ringing(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """Alarm ringing follows the side's alarm, with or without Biometrics."""
  sensor = hass.states.get('binary_sensor.pod_4_left_side_alarm_ringing')
  assert isinstance(sensor, State)
  assert sensor.state == 'off'
  assert sensor.attributes.get('friendly_name') == (
    'Pod 4 left side Alarm ringing'
  )
  assert sensor.attributes.get('device_class') is None
  assert sensor.attributes.get('icon') == 'mdi:bell-ring'

  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  new_data = deepcopy(coordinator.data)
  new_data['status']['left']['isAlarmVibrating'] = True
  new_data['services']['biometrics']['enabled'] = False

  coordinator.async_set_updated_data(new_data)
  await hass.async_block_till_done()

  sensor = hass.states.get('binary_sensor.pod_4_left_side_alarm_ringing')
  assert isinstance(sensor, State)
  assert sensor.state == 'on'
  right = hass.states.get('binary_sensor.pod_4_right_side_alarm_ringing')
  assert isinstance(right, State)
  assert right.state == 'off'


async def test_alarm_ringing_follows_status_frames(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
  mock_device_status: dict[str, Any],
) -> None:
  """A device-status frame flips Alarm ringing without a fetch."""
  fetches = len(fake_pod.gets)
  await fake_pod.push(
    'device-status',
    {'right': {**mock_device_status['right'], 'isAlarmVibrating': True}},
  )
  await fake_pod.settle()

  sensor = hass.states.get('binary_sensor.pod_4_right_side_alarm_ringing')
  assert isinstance(sensor, State)
  assert sensor.state == 'on'
  assert len(fake_pod.gets) == fetches


@pytest.mark.parametrize(
  'last_updated_at',
  [None, (datetime.now(UTC) - timedelta(minutes=5, seconds=10)).isoformat()],
)
async def test_presence_unknown_when_stream_stopped(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  last_updated_at: str | None,
) -> None:
  """Presence is unknown once the stream has not reported for 5 minutes."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  new_data = deepcopy(coordinator.data)
  new_data['presence']['left'] = {
    'present': True,
    'lastUpdatedAt': last_updated_at,
  }

  coordinator.async_set_updated_data(new_data)
  await hass.async_block_till_done()

  sensor = hass.states.get('binary_sensor.pod_4_left_side_presence')
  assert isinstance(sensor, State)
  assert sensor.state == 'unknown'


async def test_presence_states_translated(hass: HomeAssistant) -> None:
  """Presence reads In bed and Empty."""
  translations = await translation.async_get_translations(
    hass, 'en', 'entity', [DOMAIN]
  )
  key = f'component.{DOMAIN}.entity.binary_sensor.presence.state'

  assert translations[f'{key}.on'] == 'In bed'
  assert translations[f'{key}.off'] == 'Empty'


MISSED = {
  'left': 'binary_sensor.pod_4_left_side_missed_alarm',
  'right': 'binary_sensor.pod_4_right_side_missed_alarm',
}


@pytest.mark.usefixtures('integration')
async def test_missed_alarm_newest_per_side(hass: HomeAssistant) -> None:
  """Missed alarm is on with the newest missed alarm of that side."""
  left = hass.states.get(MISSED['left'])
  assert isinstance(left, State)
  assert left.state == 'on'
  assert left.attributes.get('friendly_name') == 'Pod 4 left side Missed alarm'
  assert left.attributes.get('device_class') == 'problem'
  assert left.attributes.get('at') == datetime(2026, 11, 26, 15, tzinfo=UTC)
  assert left.attributes.get('reason') == 'not-running'

  # The right side's newer alarm does not count for the left.
  right = hass.states.get(MISSED['right'])
  assert isinstance(right, State)
  assert right.state == 'on'
  assert right.attributes.get('at') == datetime(
    2026, 11, 27, 14, 30, tzinfo=UTC
  )
  assert right.attributes.get('reason') == 'side-off'


@pytest.mark.parametrize('mock_missed_alarms', [{'missed': []}])
@pytest.mark.usefixtures('integration')
async def test_missed_alarm_off_when_none(hass: HomeAssistant) -> None:
  """With no missed alarm, both sides are off."""
  for entity_id in MISSED.values():
    state = hass.states.get(entity_id)
    assert isinstance(state, State)
    assert state.state == 'off'
    assert 'reason' not in state.attributes


@pytest.mark.usefixtures('integration')
async def test_missed_alarm_sensor_removed(hass: HomeAssistant) -> None:
  """The timestamp sensor it replaces is gone."""
  assert hass.states.get('sensor.pod_4_left_side_missed_alarm') is None
