"""Tests for Free Sleep button entities."""

import pytest
from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN
from homeassistant.components.button import SERVICE_PRESS
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from syrupy import SnapshotAssertion

from custom_components.nightstand.constants import (
  ALARM_SNOOZE_ENDPOINT,
  DEVICE_STATUS_ENDPOINT,
  JOBS_ENDPOINT,
)
from tests.fake_pod import FakePod
from tests.helpers import AssertPost, Url
from tests.test_websocket import coordinator_of


async def test_button_platform(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  snapshot: SnapshotAssertion,
) -> None:
  """Test the button platform setup."""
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
      and entry.domain == 'button'
    ],
    key=lambda entry: entry['entity_id'],
  )

  assert entries == snapshot


async def test_button_prime(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
  http: AiohttpClientMocker,
  url: Url,
  assert_post: AssertPost,
) -> None:
  """Test `button.pod_4_prime_now`."""
  button = hass.states.get('button.pod_4_prime_now')

  assert button is not None
  assert button.state == 'unknown'
  assert button.attributes.get('friendly_name') == 'Pod 4 Prime now'
  assert button.attributes.get('icon') == 'mdi:water-pump'

  http.post(
    url(DEVICE_STATUS_ENDPOINT),
    json={},
    status=204,
  )

  await hass.services.async_call(
    BUTTON_DOMAIN,
    SERVICE_PRESS,
    {
      ATTR_ENTITY_ID: 'button.pod_4_prime_now',
    },
    blocking=True,
  )
  await hass.async_block_till_done()

  assert_post(
    url(DEVICE_STATUS_ENDPOINT),
    {
      'isPriming': True,
    },
  )


async def test_button_restart(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
  http: AiohttpClientMocker,
  url: Url,
  assert_post: AssertPost,
) -> None:
  """Test `button.pod_4_restart`."""
  button = hass.states.get('button.pod_4_restart')

  assert button is not None
  assert button.state == 'unknown'
  assert button.attributes.get('friendly_name') == 'Pod 4 Restart'
  assert button.attributes.get('device_class') == 'restart'

  http.post(
    url(JOBS_ENDPOINT),
    json={},
    status=204,
  )

  await hass.services.async_call(
    BUTTON_DOMAIN,
    SERVICE_PRESS,
    {
      ATTR_ENTITY_ID: 'button.pod_4_restart',
    },
    blocking=True,
  )
  await hass.async_block_till_done()

  assert_post(
    url(JOBS_ENDPOINT),
    ['reboot'],
  )


async def test_button_stop_alarm(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
  http: AiohttpClientMocker,
  url: Url,
  assert_post: AssertPost,
) -> None:
  """Test `button.pod_4_left_side_stop_alarm`."""
  button = hass.states.get('button.pod_4_left_side_stop_alarm')

  assert button is not None
  assert button.attributes.get('icon') == 'mdi:alarm-off'

  http.post(url(DEVICE_STATUS_ENDPOINT), json={}, status=204)

  await hass.services.async_call(
    BUTTON_DOMAIN,
    SERVICE_PRESS,
    {ATTR_ENTITY_ID: 'button.pod_4_left_side_stop_alarm'},
    blocking=True,
  )

  assert_post(
    url(DEVICE_STATUS_ENDPOINT), {'left': {'isAlarmVibrating': False}}
  )


SNOOZE = 'button.pod_4_left_side_snooze_alarm'


async def test_button_snooze_alarm(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """Snooze alarm asks the server to snooze that side's ringing alarm."""
  button = hass.states.get(SNOOZE)
  assert button is not None
  assert button.attributes.get('icon') == 'mdi:alarm-snooze'

  fake_pod.ringing.add('left')
  await hass.services.async_call(
    BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: SNOOZE}, blocking=True
  )

  assert fake_pod.posts[-1] == (ALARM_SNOOZE_ENDPOINT, {'side': 'left'})


async def test_button_snooze_alarm_not_ringing(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
) -> None:
  """Snoozing a side with no ringing alarm shows the server's reason."""
  with pytest.raises(
    HomeAssistantError, match='No alarm is ringing on this side'
  ):
    await hass.services.async_call(
      BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: SNOOZE}, blocking=True
    )


@pytest.mark.parametrize('button', ['stop_alarm', 'snooze_alarm'])
async def test_alarm_buttons_refetch_next_alarm(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
  button: str,
) -> None:
  """Stop and snooze refetch the next alarm, which they can move."""
  fake_pod.ringing.add('left')
  # A poll just ran, as when the alarm's job event asks for one.
  await coordinator_of(hass).async_request_refresh()
  before = fake_pod.gets.count('/api/alarms/next')

  await hass.services.async_call(
    BUTTON_DOMAIN,
    SERVICE_PRESS,
    {ATTR_ENTITY_ID: f'button.pod_4_left_side_{button}'},
    blocking=True,
  )
  await hass.async_block_till_done()

  assert fake_pod.gets.count('/api/alarms/next') == before + 1
