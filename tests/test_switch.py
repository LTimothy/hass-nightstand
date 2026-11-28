"""Tests for the switch platform."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from syrupy import SnapshotAssertion

from custom_components.nightstand.constants import DOMAIN
from tests.helpers import AssertPost, Url

PAUSE = 'switch.pod_4_left_side_pause_schedule'


async def test_switch_platform(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  snapshot: SnapshotAssertion,
) -> None:
  """Test the switch platform setup."""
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
      and entry.domain == 'switch'
    ],
    key=lambda entry: entry['entity_id'],
  )

  assert entries == snapshot


async def test_pause_schedule_mirrors_settings(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """Pause schedule is on while the stored pause holds."""
  state = hass.states.get(PAUSE)
  assert isinstance(state, State)
  assert state.state == 'off'

  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  new_data = deepcopy(coordinator.data)
  new_data['settings']['left']['scheduleOverrides']['pause'] = {
    'active': True,
    'expiresAt': (datetime.now(UTC) + timedelta(hours=2)).isoformat(),
  }
  coordinator.async_set_updated_data(new_data)
  await hass.async_block_till_done()

  state = hass.states.get(PAUSE)
  assert isinstance(state, State)
  assert state.state == 'on'


async def test_pause_schedule_turn_on_pauses_tonight_only(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
  http: AiohttpClientMocker,
  url: Url,
  assert_post: AssertPost,
) -> None:
  """Turning it on pauses until tonight's power off, in the Pod's zone."""
  off = (datetime.now(UTC) + timedelta(hours=5)).replace(microsecond=0)
  http.get(
    url('/api/rhythms/sleeps'),
    json=[
      {
        'side': 'left',
        'events': [
          {'kind': 'power-on', 'at': datetime.now(UTC).isoformat()},
          {'kind': 'power-off', 'at': off.isoformat().replace('+00:00', 'Z')},
        ],
      }
    ],
  )
  http.post(url('/api/settings'), status=204)

  await hass.services.async_call(
    'switch', 'turn_on', {'entity_id': PAUSE}, blocking=True
  )

  expires_at = off.astimezone(dt_util.get_time_zone('Europe/Berlin'))
  assert_post(
    url('/api/settings'),
    {
      'left': {
        'scheduleOverrides': {
          'pause': {
            'active': True,
            'expiresAt': expires_at.isoformat(timespec='seconds'),
          }
        }
      }
    },
  )
  state = hass.states.get(PAUSE)
  assert isinstance(state, State)
  assert state.state == 'on'


async def test_pause_schedule_turn_off_resumes(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
  http: AiohttpClientMocker,
  url: Url,
  assert_post: AssertPost,
) -> None:
  """Turning it off ends the pause."""
  http.post(url('/api/settings'), status=204)

  await hass.services.async_call(
    'switch', 'turn_off', {'entity_id': PAUSE}, blocking=True
  )

  assert_post(
    url('/api/settings'),
    {
      'left': {
        'scheduleOverrides': {'pause': {'active': False, 'expiresAt': ''}}
      }
    },
  )


async def test_pause_schedule_shows_server_refusal(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
  http: AiohttpClientMocker,
  url: Url,
) -> None:
  """A refused pause, such as on an away side, shows the server's reason."""
  message: dict[str, Any] = {
    'error': "Turn off away mode before pausing this side's schedule"
  }
  http.get(url('/api/rhythms/sleeps'), json=[])
  http.post(url('/api/settings'), status=400, json=message)

  with pytest.raises(HomeAssistantError, match='Turn off away mode'):
    await hass.services.async_call(
      'switch', 'turn_on', {'entity_id': PAUSE}, blocking=True
    )


@pytest.mark.parametrize(
  'expires_at',
  [(datetime.now(UTC) + timedelta(days=3)).isoformat(), ''],
  ids=['later_date', 'until_resumed'],
)
async def test_pause_schedule_turn_on_keeps_longer_pause(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  http: AiohttpClientMocker,
  url: Url,
  expires_at: str,
) -> None:
  """Turning it on while already paused keeps the pause set in the app."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  new_data = deepcopy(coordinator.data)
  new_data['settings']['left']['scheduleOverrides']['pause'] = {
    'active': True,
    'expiresAt': expires_at,
  }
  coordinator.async_set_updated_data(new_data)
  await hass.async_block_till_done()
  http.get(url('/api/rhythms/sleeps'), json=[])
  http.post(url('/api/settings'), status=204)

  await hass.services.async_call(
    'switch', 'turn_on', {'entity_id': PAUSE}, blocking=True
  )

  assert not [call for call in http.mock_calls if call[0].upper() == 'POST']
  state = hass.states.get(PAUSE)
  assert isinstance(state, State)
  assert state.state == 'on'


async def test_pause_schedule_turn_on_replaces_shorter_pause(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  http: AiohttpClientMocker,
  url: Url,
  assert_post: AssertPost,
) -> None:
  """Turning it on over a pause that ends before tonight's end extends it."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  new_data = deepcopy(coordinator.data)
  new_data['settings']['left']['scheduleOverrides']['pause'] = {
    'active': True,
    'expiresAt': (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
  }
  coordinator.async_set_updated_data(new_data)
  await hass.async_block_till_done()
  off = (datetime.now(UTC) + timedelta(hours=5)).replace(microsecond=0)
  http.get(
    url('/api/rhythms/sleeps'),
    json=[
      {'side': 'left', 'events': [{'kind': 'power-off', 'at': off.isoformat()}]}
    ],
  )
  http.post(url('/api/settings'), status=204)

  await hass.services.async_call(
    'switch', 'turn_on', {'entity_id': PAUSE}, blocking=True
  )

  expires_at = off.astimezone(dt_util.get_time_zone('Europe/Berlin'))
  assert_post(
    url('/api/settings'),
    {
      'left': {
        'scheduleOverrides': {
          'pause': {
            'active': True,
            'expiresAt': expires_at.isoformat(timespec='seconds'),
          }
        }
      }
    },
  )


async def test_restart_before_priming_needs_prime_daily(
  hass: HomeAssistant, integration: MockConfigEntry
) -> None:
  """Restart before priming is unavailable while Prime daily is off."""
  entity_id = 'switch.pod_4_restart_before_priming'
  state = hass.states.get(entity_id)
  assert isinstance(state, State)
  assert state.state == 'on'

  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  new_data = deepcopy(coordinator.data)
  new_data['settings']['primePodDaily']['enabled'] = False
  coordinator.async_set_updated_data(new_data)
  await hass.async_block_till_done()

  state = hass.states.get(entity_id)
  assert isinstance(state, State)
  assert state.state == 'unavailable'
