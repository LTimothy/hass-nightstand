"""Tests for the datetime platform."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta

import pytest
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.nightstand.constants import DOMAIN
from tests.helpers import AssertPost, Url

ALARM = 'datetime.pod_4_left_side_one_time_alarm'
CLEAR = 'button.pod_4_left_side_clear_one_time_alarm'


async def set_one_off(
  hass: HomeAssistant, entry: MockConfigEntry, *, enabled: bool, fire_at: str
) -> None:
  """Store a one-time alarm on the left side."""
  _pod, coordinator = hass.data[DOMAIN][entry.entry_id]
  data = deepcopy(coordinator.data)
  data['settings']['left']['oneOffAlarm'].update(
    {'enabled': enabled, 'fireAt': fire_at}
  )
  coordinator.async_set_updated_data(data)
  await hass.async_block_till_done()


async def test_one_time_alarm_shows_future_alarm(
  hass: HomeAssistant, integration: MockConfigEntry
) -> None:
  """An enabled alarm in the future is shown."""
  at = (datetime.now(UTC) + timedelta(hours=8)).replace(microsecond=0)
  await set_one_off(hass, integration, enabled=True, fire_at=at.isoformat())

  state = hass.states.get(ALARM)
  assert isinstance(state, State)
  assert state.state == at.isoformat()
  assert state.attributes.get('friendly_name') == (
    'Pod 4 left side One-time alarm'
  )


@pytest.mark.parametrize(
  ('enabled', 'hours'), [(False, 8), (True, -1), (True, None)]
)
async def test_one_time_alarm_unknown_when_off_or_past(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  enabled: bool,
  hours: int | None,
) -> None:
  """A disabled, past or empty alarm is unknown."""
  fire_at = (
    ''
    if hours is None
    else (datetime.now(UTC) + timedelta(hours=hours)).isoformat()
  )
  await set_one_off(hass, integration, enabled=enabled, fire_at=fire_at)

  state = hass.states.get(ALARM)
  assert isinstance(state, State)
  assert state.state == 'unknown'


async def test_one_time_alarm_set_posts_body(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
  http: AiohttpClientMocker,
  url: Url,
  assert_post: AssertPost,
) -> None:
  """Setting the alarm enables it at that time, in the Pod's zone."""
  at = (datetime.now(UTC) + timedelta(hours=8)).replace(microsecond=0)
  http.post(url('/api/settings'), status=204)

  await hass.services.async_call(
    'datetime',
    'set_value',
    {'entity_id': ALARM, 'datetime': at},
    blocking=True,
  )

  local = at.astimezone(dt_util.get_time_zone('Europe/Berlin'))
  assert_post(
    url('/api/settings'),
    {
      'left': {
        'oneOffAlarm': {
          'enabled': True,
          'fireAt': local.isoformat(timespec='seconds'),
        }
      }
    },
  )
  state = hass.states.get(ALARM)
  assert isinstance(state, State)
  assert state.state == at.isoformat()


async def test_one_time_alarm_rejects_past_time(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
  assert_post: AssertPost,
  url: Url,
) -> None:
  """A time at or before now is refused without a request."""
  with pytest.raises(HomeAssistantError, match='Pick a time in the future'):
    await hass.services.async_call(
      'datetime',
      'set_value',
      {'entity_id': ALARM, 'datetime': datetime.now(UTC) - timedelta(1)},
      blocking=True,
    )
  assert_post(url('/api/settings'), requests=0)


async def test_one_time_alarm_unavailable_with_feature_off(
  hass: HomeAssistant, integration: MockConfigEntry
) -> None:
  """The alarm and its clear button follow the One-time alarm feature."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  data = deepcopy(coordinator.data)
  data['settings']['features']['oneOffAlarms'] = False
  coordinator.async_set_updated_data(data)
  await hass.async_block_till_done()

  for entity_id in (ALARM, CLEAR):
    state = hass.states.get(entity_id)
    assert isinstance(state, State)
    assert state.state == 'unavailable'


async def test_clear_one_time_alarm_posts_disabled(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  http: AiohttpClientMocker,
  url: Url,
  assert_post: AssertPost,
) -> None:
  """Clear one-time alarm turns the alarm off."""
  at = datetime.now(UTC) + timedelta(hours=8)
  await set_one_off(hass, integration, enabled=True, fire_at=at.isoformat())
  http.post(url('/api/settings'), status=204)

  await hass.services.async_call(
    'button', 'press', {'entity_id': CLEAR}, blocking=True
  )

  assert_post(
    url('/api/settings'), {'left': {'oneOffAlarm': {'enabled': False}}}
  )
  state = hass.states.get(ALARM)
  assert isinstance(state, State)
  assert state.state == 'unknown'
