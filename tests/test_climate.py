"""Tests for the climate platform."""

from homeassistant.components.climate import (
  ATTR_HVAC_MODE,
  SERVICE_SET_HVAC_MODE,
  SERVICE_SET_TEMPERATURE,
  HVACMode,
)
from homeassistant.components.climate import DOMAIN as CLIMATE_DOMAIN
from homeassistant.const import (
  ATTR_ENTITY_ID,
  ATTR_TEMPERATURE,
  SERVICE_TURN_OFF,
  SERVICE_TURN_ON,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from syrupy import SnapshotAssertion
from yarl import URL

from custom_components.nightstand.constants import DEVICE_STATUS_ENDPOINT
from tests.helpers import Url


async def test_climate_platform(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  snapshot: SnapshotAssertion,
) -> None:
  """Test the climate platform setup."""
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
      and entry.domain == 'climate'
    ],
    key=lambda entry: entry['entity_id'],
  )

  assert entries == snapshot


async def test_climate_power_sends_only_power(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
  http: AiohttpClientMocker,
  url: Url,
) -> None:
  """Power writes carry no temperature, so they are not a change by hand."""
  http.post(url(DEVICE_STATUS_ENDPOINT), json={}, status=204)
  entity = {ATTR_ENTITY_ID: 'climate.pod_4_left_side_temperature'}

  await hass.services.async_call(
    CLIMATE_DOMAIN, SERVICE_TURN_ON, entity, blocking=True
  )
  await hass.services.async_call(
    CLIMATE_DOMAIN, SERVICE_TURN_OFF, entity, blocking=True
  )
  await hass.services.async_call(
    CLIMATE_DOMAIN,
    SERVICE_SET_HVAC_MODE,
    {**entity, ATTR_HVAC_MODE: HVACMode.HEAT_COOL},
    blocking=True,
  )
  await hass.services.async_call(
    CLIMATE_DOMAIN,
    SERVICE_SET_TEMPERATURE,
    {**entity, ATTR_TEMPERATURE: 20},
    blocking=True,
  )

  bodies = [
    data
    for method, call_url, data, _ in http.mock_calls
    if method.upper() == 'POST' and call_url == URL(url(DEVICE_STATUS_ENDPOINT))
  ]
  assert bodies[:3] == [
    {'left': {'isOn': True}},
    {'left': {'isOn': False}},
    {'left': {'isOn': True}},
  ]
  assert list(bodies[3]['left']) == ['targetTemperatureF']
