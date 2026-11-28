"""Tests for the update platform."""

from copy import deepcopy
from datetime import timedelta
from unittest.mock import patch

import pytest
from aiohttp import ClientError
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant, State
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.nightstand.constants import DOMAIN, RELEASES_URL

UPDATE = 'update.pod_4_software_update'


def update_state(hass: HomeAssistant) -> State:
  """Return the state of the update entity."""
  state = hass.states.get(UPDATE)
  assert isinstance(state, State)
  return state


@pytest.mark.parametrize(
  ('installed', 'channel', 'expected', 'latest'),
  [
    ('3.11.1', 'stable', 'on', '3.12.0'),
    ('3.12.0', 'stable', 'off', '3.12.0'),
    ('3.12.0', 'beta', 'on', '3.13.0'),
  ],
)
async def test_software_update(  # noqa: PLR0913
  hass: HomeAssistant,
  integration: MockConfigEntry,
  installed: str,
  channel: str,
  expected: str,
  latest: str,
) -> None:
  """The newest release on the Pod's update channel against the Pod's."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  data = deepcopy(coordinator.data)
  data['status']['freeSleep']['version'] = installed
  data['settings']['updateChannel'] = channel
  coordinator.async_set_updated_data(data)
  await hass.async_block_till_done()

  state = update_state(hass)
  assert state.state == expected
  assert state.attributes['friendly_name'] == 'Pod 4 Software update'
  assert state.attributes['title'] == 'Nightstand'
  assert state.attributes['installed_version'] == installed
  assert state.attributes['latest_version'] == latest
  assert state.attributes['supported_features'] == 0
  assert state.attributes['release_url'] == (
    f'https://github.com/LTimothy/nightstand/releases/tag/v{latest}'
  )


@pytest.mark.parametrize('mock_releases', [{'error': 'not found'}])
async def test_software_update_unknown_before_first_fetch(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
) -> None:
  """Without a release list, the update is unknown."""
  assert update_state(hass).state == 'unknown'


async def test_software_update_fetched_every_6_hours(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  http: AiohttpClientMocker,
) -> None:
  """Polls reuse the release list until 6 hours have passed."""

  def calls() -> int:
    return sum(1 for call in http.mock_calls if str(call[1]) == RELEASES_URL)

  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  assert calls() == 1
  await coordinator.async_refresh()
  assert calls() == 1

  coordinator.releases_due_at -= timedelta(hours=6)
  await coordinator.async_refresh()
  assert calls() == 2


async def test_software_update_kept_when_fetch_fails(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """A failed fetch keeps the last release list."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  coordinator.releases_due_at -= timedelta(hours=6)

  with patch.object(coordinator.api, 'fetch_releases', side_effect=ClientError):
    await coordinator.async_refresh()

  assert coordinator.last_update_success
  assert update_state(hass).attributes['latest_version'] == '3.12.0'


@pytest.mark.parametrize('mock_releases', [{'error': 'not found'}])
async def test_software_update_retries_after_failed_fetch(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  freezer: FrozenDateTimeFactory,
) -> None:
  """A failed first fetch is retried after 15 minutes, not 6 hours."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  releases = [{'kind': 'bundle', 'version': '3.12.0', 'channel': 'stable'}]

  with patch.object(
    coordinator.api, 'fetch_releases', return_value=releases
  ) as fetch:
    await coordinator.async_refresh()
    assert not fetch.called

    freezer.tick(timedelta(minutes=15))
    await coordinator.async_refresh()
    assert fetch.call_count == 1

  assert update_state(hass).attributes['latest_version'] == '3.12.0'
