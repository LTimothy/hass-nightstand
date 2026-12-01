"""Tests for the coordinator module."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from aiohttp import ClientError
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.nightstand.api import FreeSleepAPI
from custom_components.nightstand.constants import DOMAIN, RELEASES_URL
from custom_components.nightstand.coordinator import FreeSleepCoordinator
from tests.helpers import Url


async def test_is_vitals_valid_no_data(
  hass: HomeAssistant,
  api: FreeSleepAPI,
) -> None:
  """is_vitals_valid returns False when the coordinator has no data yet."""
  coordinator = FreeSleepCoordinator(hass, api)
  assert coordinator.is_vitals_valid('left') is False


async def test_is_vitals_valid_no_timer(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """is_vitals_valid returns False when presence is False with no timer set."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]

  coordinator.presence_false_since.clear()

  assert coordinator.is_vitals_valid('left') is False
  assert coordinator.is_vitals_valid('right') is False


async def test_presence_false_since_cleared_on_refresh(  # noqa: PLR0913
  hass: HomeAssistant,
  api: FreeSleepAPI,
  http: AiohttpClientMocker,
  url: Url,
  mock_device_status: dict[str, Any],
  mock_settings: dict[str, Any],
  mock_services: dict[str, Any],
  mock_vitals: dict[str, Any],
) -> None:
  """presence_false_since is cleared when presence becomes True on refresh."""
  coordinator = FreeSleepCoordinator(hass, api)

  coordinator.presence_false_since = {
    'left': datetime.now(UTC) - timedelta(minutes=1),
    'right': datetime.now(UTC) - timedelta(minutes=1),
  }

  http.get(url('/api/deviceStatus'), json=mock_device_status)
  http.get(url('/api/settings'), json=mock_settings)
  http.get(url('/api/services'), json=mock_services)
  http.get(url('/api/metrics/vitals/summary'), json=mock_vitals)
  http.get(url('/api/alarms/next'), json={'left': None, 'right': None})
  http.get(url('/api/metrics/sleep'), json=[])
  http.get(url('/api/alarms/missed'), json={'missed': []})
  http.get(RELEASES_URL, json={'releases': []})
  http.get(
    url('/api/metrics/presence'),
    json={
      'left': {'present': True, 'lastUpdatedAt': '2025-12-18T14:00:00-06:00'},
      'right': {'present': True, 'lastUpdatedAt': '2025-12-18T14:00:00-06:00'},
    },
  )

  await coordinator.async_refresh()

  assert coordinator.last_update_success
  assert 'left' not in coordinator.presence_false_since
  assert 'right' not in coordinator.presence_false_since


async def test_failed_polls_leave_logging_to_home_assistant(
  hass: HomeAssistant,
  api: FreeSleepAPI,
  http: AiohttpClientMocker,
  url: Url,
  caplog: pytest.LogCaptureFixture,
) -> None:
  """Failed polls log only Home Assistant's one error, not one per poll."""
  coordinator = FreeSleepCoordinator(hass, api)
  http.get(url('/api/deviceStatus'), exc=ClientError('refused'))

  await coordinator.async_refresh()
  await coordinator.async_refresh()

  errors = [
    record
    for record in caplog.records
    if record.name == 'custom_components.nightstand'
    and record.levelno >= logging.ERROR
  ]
  assert len(errors) == 1
  assert 'refused' in errors[0].getMessage()


async def test_poll_stops_at_the_first_failure(
  hass: HomeAssistant,
  api: FreeSleepAPI,
  http: AiohttpClientMocker,
  url: Url,
) -> None:
  """A poll whose first fetch fails makes no further requests."""
  coordinator = FreeSleepCoordinator(hass, api)
  http.get(url('/api/deviceStatus'), exc=ClientError('refused'))
  for path in (
    '/api/settings',
    '/api/services',
    '/api/metrics/vitals/summary',
    '/api/metrics/presence',
    '/api/alarms/next',
    '/api/alarms/missed',
  ):
    http.get(url(path), json={})

  await coordinator.async_refresh()
  await hass.async_block_till_done()

  assert [call[1].path for call in http.mock_calls] == ['/api/deviceStatus']


async def test_write_during_a_poll_is_kept(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  http: AiohttpClientMocker,
  url: Url,
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  """A poll that read the settings before a write does not undo the write."""
  pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  http.post(url('/api/settings'), json={}, status=204)
  fetch_services = coordinator.api.fetch_services

  async def write_then_fetch() -> dict[str, Any]:
    await pod.sides[0].set_away_mode(enabled=True)
    return await fetch_services()

  monkeypatch.setattr(coordinator.api, 'fetch_services', write_then_fetch)
  await coordinator.async_refresh()

  assert coordinator.data['settings']['left']['awayMode'] is True


@pytest.mark.parametrize(
  'error',
  # A body without a score, and an empty or null body.
  [KeyError('score'), AttributeError('get')],
)
async def test_bad_sleep_score_does_not_fail_the_poll(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  monkeypatch: pytest.MonkeyPatch,
  error: Exception,
) -> None:
  """A sleep score reply that cannot be read keeps the last one."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  coordinator.sleep_score_fetched_at = None

  async def no_score(_side: str) -> None:
    raise error

  monkeypatch.setattr(coordinator.api, 'fetch_sleep_score', no_score)
  await coordinator.async_refresh()

  assert coordinator.last_update_success
  assert coordinator.data['sleep_score'] == {'left': 92, 'right': 92}
