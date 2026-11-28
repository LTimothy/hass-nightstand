"""
Test configuration and mock data fixtures for FreeSleepAPI.

This module provides pytest fixtures to create a FreeSleepAPI client and
mock responses for device status, settings, etc.
"""

import asyncio
import logging
from collections.abc import AsyncGenerator, Generator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from pytest_aiohttp import AiohttpServer
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.syrupy import HomeAssistantSnapshotExtension
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from syrupy import SnapshotAssertion
from yarl import URL

from custom_components.nightstand import DOMAIN, FreeSleepAPI
from custom_components.nightstand.constants import RELEASES_URL
from tests.fake_pod import FakePod
from tests.helpers import AssertPost, Json, Url


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(
  enable_custom_integrations: None,  # noqa: ARG001
) -> None:
  """Enable custom integrations for all tests."""
  return


@pytest.fixture(autouse=True)
def auto_configure_logging(caplog: pytest.LogCaptureFixture) -> None:
  """
  Configure logging for the tests to only show errors by default.

  Behaviour can be overridden in individual tests using the `caplog` fixture.
  """
  caplog.set_level(logging.ERROR)


@pytest.fixture
def snapshot(snapshot: SnapshotAssertion) -> SnapshotAssertion:
  """Return snapshot assertion fixture with the Home Assistant extension."""
  return snapshot.use_extension(HomeAssistantSnapshotExtension)


@pytest.fixture
def http(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
  """Fixture to mock `aiohttp` requests."""
  return aioclient_mock


@pytest.fixture
def assert_post(http: AiohttpClientMocker) -> AssertPost:
  """
  Assert that a POST request was made to the given URL and with expected JSON
  data.
  """

  def _assert(url: str, json: Json = None, requests: int = 1) -> None:
    calls = [
      data
      for method, call_url, data, _headers in http.mock_calls
      if method.upper() == 'POST' and call_url == URL(url)
    ]
    assert len(calls) == requests

    for data in calls:
      assert data == json

  return _assert


@pytest.fixture
def url() -> Url:
  """Fixture to generate full URLs for the API."""

  def _url(url: str | None = None) -> str:
    return f'http://example.com{url or ""}'

  return _url


@pytest.fixture
async def api(
  url: Url, http: AiohttpClientMocker
) -> AsyncGenerator[FreeSleepAPI, Any]:
  """Fixture to create a FreeSleepAPI client."""
  session = http.create_session(asyncio.get_running_loop())
  yield FreeSleepAPI(host=url(), session=session)
  await session.close()


@pytest.fixture
def mock_device_status() -> dict[str, Any]:
  """Fixture to provide a mock device status response."""
  return {
    'left': {
      'currentTemperatureLevel': -26,
      'currentTemperatureF': 75,
      'targetTemperatureF': 75,
      'secondsRemaining': 39656,
      'isOn': True,
      'isAlarmVibrating': False,
    },
    'right': {
      'currentTemperatureLevel': -64,
      'currentTemperatureF': 65,
      'targetTemperatureF': 77,
      'secondsRemaining': 0,
      'isOn': False,
      'isAlarmVibrating': False,
    },
    'coverVersion': 'Pod 4',
    'hubVersion': 'Pod 4',
    'freeSleep': {'version': '2.1.3', 'branch': 'main'},
    'waterLevel': 'true',
    'isPriming': False,
    'settings': {'v': 1, 'gainLeft': 400, 'gainRight': 400, 'ledBrightness': 0},
    'wifiStrength': 82,
    'sensorTemps': {
      'ambientC': 22.5,
      'ambientF': 73,
      'heatsinkC': 31.2,
      'leftC': 24.1,
      'rightC': 23.8,
      'lastUpdated': '2026-04-26T10:12:34Z',
    },
  }


@pytest.fixture
def mock_settings() -> dict[str, Any]:
  """Fixture to provide a mock settings response."""
  return {
    'id': 'c2471234-2a72-4f6d-89d1-f7a617d1084d',
    'timeZone': 'Europe/Berlin',
    'temperatureFormat': 'celsius',
    'rebootDaily': True,
    'left': {
      'name': 'Left',
      'awayMode': False,
      'scheduleOverrides': {
        'temperatureSchedules': {'disabled': False, 'expiresAt': ''},
        'alarm': {'disabled': False, 'timeOverride': '', 'expiresAt': ''},
        'pause': {'active': False, 'expiresAt': ''},
      },
      'oneOffAlarm': {
        'enabled': False,
        'fireAt': '',
        'vibrationIntensity': 100,
        'vibrationPattern': 'rise',
        'duration': 30,
      },
      'taps': {
        'doubleTap': {
          'type': 'temperature',
          'change': 'decrement',
          'amount': 1,
        },
        'tripleTap': {
          'type': 'temperature',
          'change': 'increment',
          'amount': 1,
        },
        'quadTap': {
          'type': 'alarm',
          'behavior': 'dismiss',
          'snoozeDuration': 60,
          'inactiveAlarmBehavior': 'power',
        },
      },
    },
    'right': {
      'name': 'Right',
      'awayMode': False,
      'scheduleOverrides': {
        'temperatureSchedules': {'disabled': False, 'expiresAt': ''},
        'alarm': {'disabled': False, 'timeOverride': '', 'expiresAt': ''},
        'pause': {'active': False, 'expiresAt': ''},
      },
      'oneOffAlarm': {
        'enabled': False,
        'fireAt': '',
        'vibrationIntensity': 100,
        'vibrationPattern': 'rise',
        'duration': 30,
      },
      'taps': {
        'doubleTap': {
          'type': 'temperature',
          'change': 'decrement',
          'amount': 1,
        },
        'tripleTap': {
          'type': 'temperature',
          'change': 'increment',
          'amount': 1,
        },
        'quadTap': {
          'type': 'alarm',
          'behavior': 'dismiss',
          'snoozeDuration': 60,
          'inactiveAlarmBehavior': 'power',
        },
      },
    },
    'primePodDaily': {'enabled': True, 'time': '14:00'},
    'updateChannel': 'stable',
    'features': {'sleepScore': True, 'oneOffAlarms': True},
  }


@pytest.fixture
def mock_services() -> dict[str, Any]:
  """Fixture to provide a mock services response."""
  return {
    'sentryLogging': {'enabled': True},
    'biometrics': {
      'enabled': True,
      'jobs': {
        'installation': {
          'name': 'Biometrics installation',
          'message': '',
          'status': 'healthy',
          'description': 'Whether or not biometrics was installed successfully',
          'timestamp': '',
        },
        'stream': {
          'name': 'Biometrics stream',
          'message': '',
          'status': 'healthy',
          'description': 'Consumes the sensor data as a stream and calculates'
          'biometrics',
          'timestamp': '2025-12-04T11:06:15.795394+00:00',
        },
        'analyzeSleepLeft': {
          'name': 'Analyze sleep - left',
          'message': '',
          'status': 'healthy',
          'description': 'Analyzes sleep period',
          'timestamp': '2025-12-04T08:01:43.529467+00:00',
        },
        'analyzeSleepRight': {
          'name': 'Analyze sleep - right',
          'message': 'healthy',
          'status': 'failed',
          'description': 'Analyzes sleep period',
          'timestamp': '2025-11-25T10:18:45.446482+00:00',
        },
        'calibrateLeft': {
          'name': 'Calibration job - Left',
          'message': '',
          'status': 'healthy',
          'description': 'Calculates presence thresholds for cap sensor data',
          'timestamp': '2025-12-03T13:00:46.590535+00:00',
        },
        'calibrateRight': {
          'name': 'Calibration job - Right',
          'message': '',
          'status': 'healthy',
          'description': 'Calculates presence thresholds for cap sensor data',
          'timestamp': '2025-12-03T13:30:55.128390+00:00',
        },
      },
    },
  }


@pytest.fixture
def mock_vitals() -> dict[str, Any]:
  """Fixture to provide a mock vitals response."""
  return {
    'heartRate': 60,
    'respirationRate': 15,
    'avgHeartRate': 50,
    'avgHRV': 40,
    'avgBreathingRate': 14,
  }


@pytest.fixture
def mock_presence() -> dict[str, Any]:
  """Fixture to provide a mock presence response."""
  # Fresh, since older reports mean the stream stopped.
  now = datetime.now(UTC).isoformat()
  return {
    'left': {
      'present': False,
      'lastUpdatedAt': now,
    },
    'right': {
      'present': False,
      'lastUpdatedAt': now,
    },
  }


@pytest.fixture
def mock_sleep_records() -> list[dict[str, Any]]:
  """Fixture to provide a mock sleep records response."""
  return [
    {
      'id': 1,
      'side': 'left',
      'entered_bed_at': '2026-11-25T22:04:00-08:00',
      'left_bed_at': '2026-11-26T06:31:00-08:00',
      'sleep_period_seconds': 30420,
      'times_exited_bed': 1,
      'present_intervals': [],
      'not_present_intervals': [],
    },
    {
      'id': 2,
      'side': 'left',
      'entered_bed_at': '2026-11-26T22:10:00-08:00',
      'left_bed_at': '2026-11-27T06:40:00-08:00',
      'sleep_period_seconds': 30600,
      'times_exited_bed': 0,
      'present_intervals': [],
      'not_present_intervals': [],
    },
  ]


@pytest.fixture
def mock_sleep_score() -> dict[str, Any]:
  """Fixture to provide a mock sleep score response."""
  return {
    'active': True,
    'score': 92,
    'components': {
      'duration': {
        'score': 98,
        'weight': 0.4,
        'value': '8h 30m in bed',
        'available': True,
      },
      'continuity': {
        'score': 100,
        'weight': 0.3,
        'value': '0 trips out of bed',
        'available': True,
      },
    },
  }


@pytest.fixture
def mock_next_alarm() -> dict[str, Any]:
  """Fixture to provide a mock next alarm response."""
  return {'left': {'at': '2026-11-28T07:00:00-08:00'}, 'right': None}


@pytest.fixture
def mock_missed_alarms() -> dict[str, Any]:
  """Fixture to provide a mock missed alarms response."""
  return {
    'missed': [
      {
        'id': 'left-2026-11-25T15:00:00.000Z-late',
        'side': 'left',
        'at': '2026-11-25T15:00:00.000Z',
        'reason': 'late',
        'recordedAt': '2026-11-25T15:20:00.000Z',
      },
      {
        'id': 'left-2026-11-26T15:00:00.000Z-not-running',
        'side': 'left',
        'at': '2026-11-26T15:00:00.000Z',
        'reason': 'not-running',
        'recordedAt': '2026-11-26T15:41:12.000Z',
      },
      {
        'id': 'right-2026-11-27T14:30:00.000Z-side-off',
        'side': 'right',
        'at': '2026-11-27T14:30:00.000Z',
        'reason': 'side-off',
        'recordedAt': '2026-11-27T14:30:10.000Z',
      },
    ]
  }


@pytest.fixture
def mock_releases() -> dict[str, Any]:
  """Fixture to provide a mock releases.json response."""
  return {
    'channels': ['stable', 'beta'],
    'releases': [
      {'kind': 'bundle', 'version': '3.13.0', 'channel': 'beta'},
      {'kind': 'bundle', 'version': '3.12.0', 'channel': 'stable'},
    ],
  }


@pytest.fixture
def mock_coordinator_data(
  mock_device_status: dict[str, Any],
  mock_settings: dict[str, Any],
  mock_services: dict[str, Any],
  mock_vitals: dict[str, Any],
  mock_presence: dict[str, Any],
) -> dict[str, Any]:
  """Fixture to provide mock coordinator data."""
  return {
    'services': mock_services,
    'settings': mock_settings,
    'status': mock_device_status,
    'vitals': {
      'left': mock_vitals,
      'right': mock_vitals,
    },
    'presence': {
      'left': mock_presence['left'],
      'right': mock_presence['right'],
    },
    'sleep_score': {'left': 92, 'right': 92},
    'sleep_record': {'left': None, 'right': None},
    'next_alarm': {'left': None, 'right': None},
    'releases': None,
    'missed_alarms': [],
  }


@pytest.fixture
def mock_config_entry(
  url: Url,
) -> MockConfigEntry:
  """Fixture to provide a mock config entry."""
  return MockConfigEntry(
    domain=DOMAIN,
    data={
      'host': url(),
    },
    entry_id='test',
    version=0,
    minor_version=1,
  )


@pytest.fixture
async def integration(  # noqa: PLR0913
  hass: HomeAssistant,
  http: AiohttpClientMocker,
  url: Url,
  mock_device_status: dict[str, Any],
  mock_settings: dict[str, Any],
  mock_services: dict[str, Any],
  mock_vitals: dict[str, Any],
  mock_presence: dict[str, Any],
  mock_sleep_records: list[dict[str, Any]],
  mock_sleep_score: dict[str, Any],
  mock_next_alarm: dict[str, Any],
  mock_missed_alarms: dict[str, Any],
  mock_releases: dict[str, Any],
  mock_config_entry: MockConfigEntry,
) -> MockConfigEntry:
  """
  Fixture to set up the FreeSleep integration.

  It mocks the necessary HTTP responses and sets up the config entry in Home
  Assistant.
  """
  http.get(url('/api/deviceStatus'), json=mock_device_status)
  http.get(url('/api/settings'), json=mock_settings)
  http.get(url('/api/services'), json=mock_services)
  http.get(url('/api/metrics/vitals/summary'), json=mock_vitals)
  http.get(url('/api/metrics/presence'), json=mock_presence)
  http.get(url('/api/metrics/sleep'), json=mock_sleep_records)
  http.get(url('/api/metrics/sleep-score'), json=mock_sleep_score)
  http.get(url('/api/alarms/next'), json=mock_next_alarm)
  http.get(url('/api/alarms/missed'), json=mock_missed_alarms)
  http.get(RELEASES_URL, json=mock_releases)

  mock_config_entry.add_to_hass(hass)

  await hass.config_entries.async_setup(mock_config_entry.entry_id)
  await hass.async_block_till_done()
  return mock_config_entry


@pytest.fixture
async def fake_pod(  # noqa: PLR0913
  aiohttp_server: AiohttpServer,
  socket_enabled: None,  # noqa: ARG001
  mock_device_status: dict[str, Any],
  mock_settings: dict[str, Any],
  mock_services: dict[str, Any],
  mock_vitals: dict[str, Any],
  mock_presence: dict[str, Any],
  mock_sleep_records: list[dict[str, Any]],
  mock_sleep_score: dict[str, Any],
  mock_next_alarm: dict[str, Any],
  mock_missed_alarms: dict[str, Any],
  mock_releases: dict[str, Any],
) -> AsyncGenerator[FakePod]:
  """Fixture to run a local fake Pod on a real socket."""
  pod = FakePod(
    {
      '/api/deviceStatus': mock_device_status,
      '/api/settings': mock_settings,
      '/api/services': mock_services,
      '/api/metrics/vitals/summary': mock_vitals,
      '/api/metrics/presence': mock_presence,
      '/api/metrics/sleep': mock_sleep_records,
      '/api/metrics/sleep-score': mock_sleep_score,
      '/api/alarms/next': mock_next_alarm,
      '/api/alarms/missed': mock_missed_alarms,
      '/releases.json': mock_releases,
    }
  )
  server = await aiohttp_server(pod.app)
  pod.url = str(server.make_url('')).rstrip('/')
  # The release list comes from GitHub, served here by the fake Pod.
  with patch(
    'custom_components.nightstand.api.RELEASES_URL', f'{pod.url}/releases.json'
  ):
    yield pod


@pytest.fixture
async def pushed_integration(
  hass: HomeAssistant, fake_pod: FakePod
) -> AsyncGenerator[MockConfigEntry]:
  """Fixture to set up the integration against the fake Pod."""
  entry = MockConfigEntry(
    domain=DOMAIN,
    data={'host': fake_pod.url},
    entry_id='pushed',
    version=0,
    minor_version=1,
  )
  entry.add_to_hass(hass)
  await hass.config_entries.async_setup(entry.entry_id)
  await hass.async_block_till_done()
  await fake_pod.wait_connected()
  yield entry
  # Unload before the fake Pod stops, so the listener does not reconnect.
  await hass.config_entries.async_unload(entry.entry_id)
  await hass.async_block_till_done()


@pytest.fixture
def fast_reconnect() -> Generator[None]:
  """Shorten the listener's reconnect wait."""
  with patch('custom_components.nightstand.websocket.RECONNECT_MIN_S', 0.01):
    yield
