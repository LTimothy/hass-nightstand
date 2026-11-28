"""Tests for the sensor platform."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import patch

import pytest
from aiohttp import ClientError
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from syrupy import SnapshotAssertion
from yarl import URL

from custom_components.nightstand.constants import DOMAIN
from tests.fake_pod import FakePod


async def test_sensor_platform(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  snapshot: SnapshotAssertion,
) -> None:
  """Test the sensor platform setup."""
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
      and entry.domain == 'sensor'
    ],
    key=lambda entry: entry['entity_id'],
  )

  assert entries == snapshot


VITALS_ENTITY_IDS = [
  'sensor.pod_4_left_side_heart_rate',
  'sensor.pod_4_right_side_heart_rate',
]

VITALS_EXPECTED_VALUES = [
  ('sensor.pod_4_left_side_heart_rate', '50'),
  ('sensor.pod_4_right_side_heart_rate', '50'),
]


@pytest.mark.usefixtures('integration')
async def test_vitals_sensors_available_during_grace_window(
  hass: HomeAssistant,
) -> None:
  """Vitals sensors still report values just after presence is lost."""
  # The integration fixture starts with present=False, so presence_false_since
  # is set to "now" — we are inside the 5-minute grace window.
  for entity_id, expected in VITALS_EXPECTED_VALUES:
    sensor = hass.states.get(entity_id)
    assert isinstance(sensor, State)
    assert sensor.state == expected, (
      f'{entity_id} should show {expected} within the grace window'
    )


async def test_vitals_sensors_unknown_after_grace_window(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """Vitals sensors report unknown once the grace window has elapsed."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]

  expired = datetime.now(UTC) - timedelta(minutes=6)
  coordinator.presence_false_since = {'left': expired, 'right': expired}

  coordinator.async_set_updated_data(coordinator.data)
  await hass.async_block_till_done()

  for entity_id in VITALS_ENTITY_IDS:
    sensor = hass.states.get(entity_id)
    assert isinstance(sensor, State)
    assert sensor.state == 'unknown', (
      f'{entity_id} should be unknown after the grace window'
    )


async def test_vitals_sensors_available_when_present(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """Vitals sensors report values when someone is present in bed."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  new_data = deepcopy(coordinator.data)
  new_data['presence']['left']['present'] = True
  new_data['presence']['right']['present'] = True

  coordinator.async_set_updated_data(new_data)
  await hass.async_block_till_done()

  for entity_id, expected in VITALS_EXPECTED_VALUES:
    sensor = hass.states.get(entity_id)
    assert isinstance(sensor, State)
    assert sensor.state == expected, (
      f'{entity_id} should be {expected} when present'
    )


async def test_vitals_sensors_unknown_when_zero(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """A vitals value of 0 means no reading, so the sensor reports unknown."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  new_data = deepcopy(coordinator.data)
  new_data['presence']['left']['present'] = True
  new_data['vitals']['left'] = {'avgHeartRate': 0, 'avgBreathingRate': 0}

  coordinator.async_set_updated_data(new_data)
  await hass.async_block_till_done()

  sensor = hass.states.get('sensor.pod_4_left_side_heart_rate')
  assert isinstance(sensor, State)
  assert sensor.state == 'unknown'


async def test_breathing_rate_off_by_default(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
) -> None:
  """Breathing rate is registered but disabled until the user turns it on."""
  registry = entity_registry.async_get(hass)
  entry = registry.async_get('sensor.pod_4_left_side_breathing_rate')

  assert entry is not None
  assert entry.disabled_by is entity_registry.RegistryEntryDisabler.INTEGRATION


TEMPERATURES = [
  ('sensor.pod_4_room_temperature', '22.5'),
  ('sensor.pod_4_left_side_bed_temperature', '24.1'),
  ('sensor.pod_4_right_side_bed_temperature', '23.8'),
]


@pytest.mark.usefixtures('integration')
async def test_temperature_sensors(hass: HomeAssistant) -> None:
  """Room and bed temperatures come from the status sensor temperatures."""
  for entity_id, expected in TEMPERATURES:
    sensor = hass.states.get(entity_id)
    assert isinstance(sensor, State)
    assert sensor.state == expected
    assert sensor.attributes.get('unit_of_measurement') == '°C'
    assert sensor.attributes.get('device_class') == 'temperature'
    assert sensor.attributes.get('state_class') == 'measurement'


@pytest.mark.parametrize(
  ('sensor_temps', 'entity_ids'),
  [
    (None, [entity_id for entity_id, _value in TEMPERATURES]),
    (
      {'ambientC': 22.5},
      [
        'sensor.pod_4_left_side_bed_temperature',
        'sensor.pod_4_right_side_bed_temperature',
      ],
    ),
  ],
)
async def test_temperature_sensors_unknown_without_reading(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  sensor_temps: dict[str, float] | None,
  entity_ids: list[str],
) -> None:
  """A temperature the Pod has not reported shows unknown."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  new_data = deepcopy(coordinator.data)
  new_data['status']['sensorTemps'] = sensor_temps

  coordinator.async_set_updated_data(new_data)
  await hass.async_block_till_done()

  for entity_id in entity_ids:
    sensor = hass.states.get(entity_id)
    assert isinstance(sensor, State)
    assert sensor.state == 'unknown'


async def test_temperature_sensors_follow_status_frames(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
  mock_device_status: dict[str, Any],
) -> None:
  """A device-status frame updates the temperatures without a fetch."""
  fetches = len(fake_pod.gets)
  await fake_pod.push(
    'device-status',
    {'sensorTemps': {**mock_device_status['sensorTemps'], 'leftC': 30.0}},
  )
  await fake_pod.settle()

  sensor = hass.states.get('sensor.pod_4_left_side_bed_temperature')
  assert isinstance(sensor, State)
  assert sensor.state == '30.0'
  assert len(fake_pod.gets) == fetches


SLEEP_SCORES = [
  'sensor.pod_4_left_side_sleep_score',
  'sensor.pod_4_right_side_sleep_score',
]


def sleep_score_calls(http: AiohttpClientMocker) -> list[URL]:
  """Return the sleep score requests made so far."""
  return [
    url
    for _method, url, _data, _headers in http.mock_calls
    if url.path == '/api/metrics/sleep-score'
  ]


async def enable_sleep_scores(
  hass: HomeAssistant, entry: MockConfigEntry
) -> None:
  """Turn the sleep score sensors on and reload the entry."""
  registry = entity_registry.async_get(hass)
  for entity_id in SLEEP_SCORES:
    registry.async_update_entity(entity_id, disabled_by=None)
  await hass.config_entries.async_reload(entry.entry_id)
  await hass.async_block_till_done()


async def test_sleep_score_off_by_default(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
) -> None:
  """Sleep score is registered but disabled until the user turns it on."""
  registry = entity_registry.async_get(hass)
  for entity_id in SLEEP_SCORES:
    entry = registry.async_get(entity_id)
    assert entry is not None
    assert (
      entry.disabled_by is entity_registry.RegistryEntryDisabler.INTEGRATION
    )


async def test_sleep_score_scores_newest_night(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  http: AiohttpClientMocker,
) -> None:
  """Sleep score asks for the newest sleep record's score, per side."""
  await enable_sleep_scores(hass, integration)

  for entity_id in SLEEP_SCORES:
    sensor = hass.states.get(entity_id)
    assert isinstance(sensor, State)
    assert sensor.state == '92'
    assert sensor.attributes.get('state_class') == 'measurement'
    assert sensor.attributes.get('unit_of_measurement') is None

  calls = sleep_score_calls(http)
  assert {call.query['side'] for call in calls} == {'left', 'right'}
  for call in calls:
    assert call.query['startTime'] == '2026-11-26T22:10:00-08:00'
    assert call.query['endTime'] == '2026-11-27T06:40:00-08:00'


@pytest.mark.parametrize('mock_sleep_records', [[]])
async def test_sleep_score_unknown_without_night(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  http: AiohttpClientMocker,
) -> None:
  """With no sleep record, sleep score is unknown and no score is asked."""
  await enable_sleep_scores(hass, integration)

  for entity_id in SLEEP_SCORES:
    sensor = hass.states.get(entity_id)
    assert isinstance(sensor, State)
    assert sensor.state == 'unknown'
  assert sleep_score_calls(http) == []


@pytest.mark.parametrize(
  'mock_sleep_score', [{'active': False, 'score': None, 'components': {}}]
)
async def test_sleep_score_unknown_when_inactive(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """Sleep score is unknown while the score or Biometrics is off."""
  await enable_sleep_scores(hass, integration)

  for entity_id in SLEEP_SCORES:
    sensor = hass.states.get(entity_id)
    assert isinstance(sensor, State)
    assert sensor.state == 'unknown'


async def test_sleep_score_fetched_at_most_every_15_minutes(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  http: AiohttpClientMocker,
) -> None:
  """Polls reuse the sleep score until 15 minutes have passed."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  assert len(sleep_score_calls(http)) == 2

  await coordinator.async_refresh()
  assert len(sleep_score_calls(http)) == 2

  coordinator.sleep_score_fetched_at -= timedelta(minutes=15)
  await coordinator.async_refresh()
  assert len(sleep_score_calls(http)) == 4


async def test_sleep_score_kept_when_fetch_fails(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """A failed sleep score fetch keeps the last scores and the rest working."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  coordinator.sleep_score_fetched_at -= timedelta(minutes=15)

  with patch.object(
    coordinator.api, 'fetch_sleep_score', side_effect=ClientError
  ):
    await coordinator.async_refresh()

  assert coordinator.last_update_success
  assert coordinator.data['sleep_score'] == {'left': 92, 'right': 92}
  assert coordinator.data['sleep_record']['left']['id'] == 2


NEXT_ALARM = '/api/alarms/next'


@pytest.mark.usefixtures('integration')
async def test_next_alarm(hass: HomeAssistant) -> None:
  """Next alarm shows each side's next scheduled alarm, or unknown."""
  left = hass.states.get('sensor.pod_4_left_side_next_alarm')
  assert isinstance(left, State)
  assert left.state == '2026-11-28T15:00:00+00:00'
  assert left.attributes.get('device_class') == 'timestamp'

  right = hass.states.get('sensor.pod_4_right_side_next_alarm')
  assert isinstance(right, State)
  assert right.state == 'unknown'


async def test_next_alarm_unavailable_on_older_server(
  hass: HomeAssistant,
  fake_pod: FakePod,
) -> None:
  """A server without the next alarm route still sets up."""
  del fake_pod.rest[NEXT_ALARM]
  entry = MockConfigEntry(
    domain=DOMAIN, data={'host': fake_pod.url}, version=0, minor_version=1
  )
  entry.add_to_hass(hass)
  assert await hass.config_entries.async_setup(entry.entry_id)
  await hass.async_block_till_done()
  await fake_pod.wait_connected()

  sensor = hass.states.get('sensor.pod_4_left_side_next_alarm')
  assert isinstance(sensor, State)
  assert sensor.state == 'unavailable'
  climate = hass.states.get('climate.pod_4_left_side_temperature')
  assert isinstance(climate, State)
  assert climate.state != 'unavailable'

  await hass.config_entries.async_unload(entry.entry_id)
  await hass.async_block_till_done()


@pytest.mark.parametrize(
  ('channel', 'payload', 'fetches'),
  [
    ('job-event', {'jobName': 'setupJobs', 'status': 'ok'}, 1),
    ('job-event', {'jobName': 'alarm-left', 'status': 'started'}, 1),
    ('job-event', {'jobName': 'alarm-right', 'status': 'ok'}, 1),
    ('job-event', {'jobName': 'setupJobs', 'status': 'fail'}, 0),
    ('job-event', {'jobName': 'prime', 'status': 'ok'}, 0),
    ('device-status', {'isPriming': True}, 0),
  ],
)
async def test_next_alarm_refetched_on_job_events(  # noqa: PLR0913
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
  channel: str,
  payload: dict[str, Any],
  fetches: int,
) -> None:
  """Schedule rebuilds and alarm jobs refetch the next alarm."""
  before = fake_pod.gets.count(NEXT_ALARM)
  await fake_pod.push(channel, payload)
  await fake_pod.settle()
  await hass.async_block_till_done()

  assert fake_pod.gets.count(NEXT_ALARM) - before == fetches


MISSED = {
  'left': 'sensor.pod_4_left_side_missed_alarm',
  'right': 'sensor.pod_4_right_side_missed_alarm',
}


@pytest.mark.usefixtures('integration')
async def test_missed_alarm_newest_per_side(hass: HomeAssistant) -> None:
  """Missed alarm is the newest missed alarm of that side, with its reason."""
  left = hass.states.get(MISSED['left'])
  assert isinstance(left, State)
  assert left.state == '2026-11-26T15:00:00+00:00'
  assert left.attributes.get('device_class') == 'timestamp'
  assert left.attributes.get('reason') == 'not-running'

  # The right side's newer alarm does not count for the left.
  right = hass.states.get(MISSED['right'])
  assert isinstance(right, State)
  assert right.state == '2026-11-27T14:30:00+00:00'
  assert right.attributes.get('reason') == 'side-off'


@pytest.mark.parametrize('mock_missed_alarms', [{'missed': []}])
@pytest.mark.usefixtures('integration')
async def test_missed_alarm_unknown_when_none(hass: HomeAssistant) -> None:
  """With no missed alarm, both sides are unknown."""
  for entity_id in MISSED.values():
    state = hass.states.get(entity_id)
    assert isinstance(state, State)
    assert state.state == 'unknown'
    assert 'reason' not in state.attributes


IN_BED = {
  'sensor.pod_4_left_side_got_into_bed': '2026-11-27T06:10:00+00:00',
  'sensor.pod_4_left_side_got_out_of_bed': '2026-11-27T14:40:00+00:00',
}


async def enable_in_bed(hass: HomeAssistant, entry: MockConfigEntry) -> None:
  """Turn the in-bed time sensors on and reload the entry."""
  registry = entity_registry.async_get(hass)
  for entity_id in IN_BED:
    registry_entry = registry.async_get(entity_id)
    assert registry_entry is not None
    assert registry_entry.disabled_by is (
      entity_registry.RegistryEntryDisabler.INTEGRATION
    )
    registry.async_update_entity(entity_id, disabled_by=None)
  await hass.config_entries.async_reload(entry.entry_id)
  await hass.async_block_till_done()


async def test_in_bed_times_from_newest_record(
  hass: HomeAssistant, integration: MockConfigEntry
) -> None:
  """Got into bed and Got out of bed come from the scored sleep record."""
  await enable_in_bed(hass, integration)

  for entity_id, expected in IN_BED.items():
    state = hass.states.get(entity_id)
    assert isinstance(state, State)
    assert state.state == expected
    assert state.attributes.get('device_class') == 'timestamp'


@pytest.mark.parametrize('mock_sleep_records', [[]])
async def test_in_bed_times_unknown_without_record(
  hass: HomeAssistant, integration: MockConfigEntry
) -> None:
  """With no sleep record, both times are unknown."""
  await enable_in_bed(hass, integration)

  for entity_id in IN_BED:
    state = hass.states.get(entity_id)
    assert isinstance(state, State)
    assert state.state == 'unknown'
