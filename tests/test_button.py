"""Tests for Free Sleep button entities."""

from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN
from homeassistant.components.button import SERVICE_PRESS
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from syrupy import SnapshotAssertion

from custom_components.nightstand.constants import (
  DEVICE_STATUS_ENDPOINT,
  JOBS_ENDPOINT,
)
from tests.helpers import AssertPost, Url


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
