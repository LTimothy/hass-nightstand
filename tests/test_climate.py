"""Tests for the climate platform."""

from typing import Any

import pytest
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
from homeassistant.util.unit_system import METRIC_SYSTEM, US_CUSTOMARY_SYSTEM
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from syrupy import SnapshotAssertion
from yarl import URL

from custom_components.nightstand.constants import (
  DEVICE_STATUS_ENDPOINT,
  DOMAIN,
)
from tests.helpers import Url

CURRENT_TEMPERATURE_KEYS = ('currentTemperatureF', 'currentTemperatureLevel')


@pytest.fixture
def no_current_temperature(mock_device_status: dict[str, Any]) -> None:
  """Drop the left side's current temperature before the integration loads."""
  for key in CURRENT_TEMPERATURE_KEYS:
    del mock_device_status['left'][key]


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
  entity = {ATTR_ENTITY_ID: 'climate.pod_4_left_side'}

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


async def test_climate_steps_whole_degrees(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """The Pod holds whole degrees, so one press moves one Fahrenheit degree."""
  hass.config.units = US_CUSTOMARY_SYSTEM
  await hass.config_entries.async_reload(integration.entry_id)
  await hass.async_block_till_done()
  states = hass.states.async_all(CLIMATE_DOMAIN)
  assert states
  for state in states:
    assert state.attributes['target_temp_step'] == 1


async def test_climate_steps_half_degrees_in_celsius(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """A 1 °C step would skip Fahrenheit targets, so it stays at 0.5."""
  hass.config.units = METRIC_SYSTEM
  await hass.config_entries.async_reload(integration.entry_id)
  await hass.async_block_till_done()
  states = hass.states.async_all(CLIMATE_DOMAIN)
  assert states
  for state in states:
    assert state.attributes['target_temp_step'] == 0.5


async def test_climate_temperatures_follow_the_unit_system(
  hass: HomeAssistant,
  integration: MockConfigEntry,
) -> None:
  """The Pod reports Fahrenheit; Home Assistant converts it for display."""
  for units, expected in (
    (US_CUSTOMARY_SYSTEM, (75, 75, 55, 110)),
    (METRIC_SYSTEM, (23.9, 23.9, 12.8, 43.3)),
  ):
    hass.config.units = units
    await hass.config_entries.async_reload(integration.entry_id)
    await hass.async_block_till_done()
    attributes = hass.states.get('climate.pod_4_left_side').attributes
    actual = tuple(
      attributes[key]
      for key in ('current_temperature', 'temperature', 'min_temp', 'max_temp')
    )
    assert actual == pytest.approx(expected, abs=0.05), units


async def test_climate_set_up_without_current_temperature(
  hass: HomeAssistant,
  no_current_temperature: None,  # noqa: ARG001
  integration: MockConfigEntry,  # noqa: ARG001
) -> None:
  """A Pod that has no current temperature yet still gets its entity."""
  state = hass.states.get('climate.pod_4_left_side')
  assert state is not None
  assert state.state == HVACMode.HEAT_COOL
  assert state.attributes['current_temperature'] is None
  assert state.attributes['temperature'] == pytest.approx(23.9, abs=0.05)


async def test_climate_current_temperature_dropped_by_an_update(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  mock_device_status: dict[str, Any],
) -> None:
  """A status frame without the current temperature shows it as unknown."""
  _pod, coordinator = hass.data[DOMAIN][integration.entry_id]
  left = {
    key: value
    for key, value in mock_device_status['left'].items()
    if key not in CURRENT_TEMPERATURE_KEYS
  }
  coordinator.handle_frame(
    {'channel': 'device-status', 'payload': {'left': left}}
  )
  await hass.async_block_till_done()

  state = hass.states.get('climate.pod_4_left_side')
  assert state is not None
  assert state.state == HVACMode.HEAT_COOL
  assert state.attributes['current_temperature'] is None
