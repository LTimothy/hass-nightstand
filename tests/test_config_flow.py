"""Tests for the config flow module."""

import logging
from collections.abc import Generator
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.config_entries import (
  SOURCE_RECONFIGURE,
  SOURCE_USER,
  ConfigFlowResult,
)
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.nightstand.config_flow import (
  validate_connection,
  validate_setup,
)
from custom_components.nightstand.constants import (
  DEVICE_STATUS_ENDPOINT,
  DOMAIN,
)
from tests.fake_pod import FakePod
from tests.helpers import Url


@pytest.fixture(autouse=True)
def skip_setup() -> Generator[None]:
  """Skip setup of the integration."""
  with (
    patch(
      'custom_components.nightstand.async_setup_entry',
      return_value=True,
    ),
    patch('custom_components.nightstand.async_unload_entry', return_value=True),
  ):
    yield


async def test_validate_connection(
  fake_pod: FakePod, hass: HomeAssistant
) -> None:
  """Test the `validate_connection` function."""
  result = await validate_connection(fake_pod.url, hass)
  assert result == 'Pod 4'


async def test_validate_connection_failure(
  http: AiohttpClientMocker,
  url: Url,
  hass: HomeAssistant,
  caplog: pytest.LogCaptureFixture,
) -> None:
  """Test the `validate_connection` function for failure."""
  caplog.set_level(logging.CRITICAL)
  http.get(url(DEVICE_STATUS_ENDPOINT), status=500)

  with pytest.raises(ValueError, match='cannot_connect'):
    await validate_connection(url(), hass)


async def test_validate_setup(fake_pod: FakePod, hass: HomeAssistant) -> None:
  """Test the `validate_setup` function."""
  user_input = {
    CONF_HOST: fake_pod.url,
  }

  name, config = await validate_setup(user_input, hass)
  assert name == 'Pod 4'
  assert config == user_input


@pytest.mark.parametrize(
  'input_url', ['invalid_url', 'ftp://example.com', 'www.example.com']
)
async def test_validate_setup_invalid_url(
  hass: HomeAssistant,
  input_url: str,
  caplog: pytest.LogCaptureFixture,
) -> None:
  """Test the `validate_setup` function for invalid URL."""
  caplog.set_level(logging.CRITICAL)

  user_input = {
    CONF_HOST: input_url,
  }

  with pytest.raises(ValueError, match='invalid_url'):
    await validate_setup(user_input, hass)


async def test_validate_setup_failure(
  http: AiohttpClientMocker, url: Url, hass: HomeAssistant
) -> None:
  """Test the `validate_setup` function for connection failure."""
  http.get(url(DEVICE_STATUS_ENDPOINT), status=500)

  user_input = {
    CONF_HOST: url(),
  }

  with pytest.raises(ValueError, match='cannot_connect'):
    await validate_setup(user_input, hass)


async def test_config_flow(
  hass: HomeAssistant,
  fake_pod: FakePod,
) -> None:
  """Test the config flow."""
  result = await hass.config_entries.flow.async_init(
    DOMAIN, context={'source': SOURCE_USER}
  )

  assert result['type'] == FlowResultType.FORM
  assert result['step_id'] == 'user'

  result = await hass.config_entries.flow.async_configure(
    result['flow_id'],
    {'host': fake_pod.url},
  )

  assert result['type'] == FlowResultType.CREATE_ENTRY
  assert result['title'] == 'Pod 4'
  assert result['data'] == {'host': fake_pod.url}


async def test_config_flow_asks_only_for_address(hass: HomeAssistant) -> None:
  """The setup form has the address field and nothing else."""
  result = await hass.config_entries.flow.async_init(
    DOMAIN, context={'source': SOURCE_USER}
  )

  schema = result['data_schema']
  assert schema is not None
  assert list(schema.schema) == [CONF_HOST]


async def test_config_flow_failure(
  hass: HomeAssistant,
  url: Url,
  http: AiohttpClientMocker,
) -> None:
  """Test the config flow for connection failure."""
  result = await hass.config_entries.flow.async_init(
    DOMAIN, context={'source': SOURCE_USER}
  )

  assert result['type'] == FlowResultType.FORM
  assert result['step_id'] == 'user'

  http.get(url(DEVICE_STATUS_ENDPOINT), status=500)

  result = await hass.config_entries.flow.async_configure(
    result['flow_id'],
    {CONF_HOST: url()},
  )

  assert result['type'] == FlowResultType.FORM
  assert result['step_id'] == 'user'
  assert result['errors'] == {CONF_HOST: 'cannot_connect'}


async def test_config_flow_invalid_param(
  hass: HomeAssistant,
) -> None:
  """Test the config flow for invalid URL parameter."""
  result = await hass.config_entries.flow.async_init(
    DOMAIN, context={'source': SOURCE_USER}
  )

  assert result['type'] == FlowResultType.FORM
  assert result['step_id'] == 'user'

  result = await hass.config_entries.flow.async_configure(
    result['flow_id'],
    {CONF_HOST: 'invalid_url'},
  )

  assert result['type'] == FlowResultType.FORM
  assert result['step_id'] == 'user'
  assert result['errors'] == {CONF_HOST: 'invalid_url'}


async def test_reconfigure_flow(
  hass: HomeAssistant,
  fake_pod: FakePod,
) -> None:
  """Test the reconfiguration flow."""
  entry = MockConfigEntry(
    domain=DOMAIN,
    data={
      CONF_HOST: fake_pod.url,
    },
    entry_id='test',
    version=0,
  )
  entry.add_to_hass(hass)

  result = await hass.config_entries.flow.async_init(
    DOMAIN, context={'source': SOURCE_RECONFIGURE, 'entry_id': entry.entry_id}
  )

  assert result['type'] == FlowResultType.FORM
  assert result['step_id'] == 'reconfigure'

  result = await hass.config_entries.flow.async_configure(
    result['flow_id'],
    {'host': fake_pod.url},
  )

  assert result['type'] == FlowResultType.ABORT
  assert result['reason'] == 'reconfigure_successful'


async def test_reconfigure_flow_invalid_param(
  hass: HomeAssistant,
  url: Url,
) -> None:
  """Test the reconfiguration flow for invalid URL parameter."""
  entry = MockConfigEntry(
    domain=DOMAIN,
    data={
      CONF_HOST: 'http://example.com',
    },
    entry_id='test',
    version=0,
  )
  entry.add_to_hass(hass)

  result = await hass.config_entries.flow.async_init(
    DOMAIN, context={'source': SOURCE_RECONFIGURE, 'entry_id': entry.entry_id}
  )

  assert result['type'] == FlowResultType.FORM
  assert result['step_id'] == 'reconfigure'

  result = await hass.config_entries.flow.async_configure(
    result['flow_id'],
    {'host': 'invalid_url'},
  )

  assert result['type'] == FlowResultType.FORM
  assert result['step_id'] == 'reconfigure'
  assert result['errors'] == {CONF_HOST: 'invalid_url'}

  with pytest.raises(InvalidData):
    await hass.config_entries.flow.async_configure(
      result['flow_id'],
      {'host': url(), 'update_interval': 60},
    )


async def start_user_flow(hass: HomeAssistant, host: str) -> ConfigFlowResult:
  """Start the user step and submit the given host."""
  result = await hass.config_entries.flow.async_init(
    DOMAIN, context={'source': SOURCE_USER}
  )
  return await hass.config_entries.flow.async_configure(
    result['flow_id'], {CONF_HOST: host}
  )


@pytest.mark.parametrize(
  'hello',
  [
    {'ts': 'x'},
    {'ts': 'x', 'server': 'other', 'version': '9.0.0'},
  ],
)
async def test_config_flow_refuses_unsupported_server(
  hass: HomeAssistant, fake_pod: FakePod, hello: dict[str, Any]
) -> None:
  """A hello without the Nightstand server field is refused."""
  fake_pod.hello = hello
  result = await start_user_flow(hass, fake_pod.url)
  assert result['type'] is FlowResultType.FORM
  assert result['errors'] == {CONF_HOST: 'unsupported_server'}


@pytest.mark.parametrize('version', ['3.11.1', '3.12.0', 'not a version'])
async def test_config_flow_accepts_supported_server(
  hass: HomeAssistant, fake_pod: FakePod, version: str
) -> None:
  """Any hello from Nightstand is accepted, including dev builds."""
  fake_pod.hello = {'ts': 'x', 'server': 'nightstand', 'version': version}
  result = await start_user_flow(hass, fake_pod.url)
  assert result['type'] is FlowResultType.CREATE_ENTRY
  assert result['title'] == 'Pod 4'


async def test_config_flow_no_socket(
  hass: HomeAssistant, fake_pod: FakePod, caplog: pytest.LogCaptureFixture
) -> None:
  """A server without the event stream is reported as unsupported."""
  caplog.set_level(logging.CRITICAL)
  fake_pod.refuse_ws = True
  result = await start_user_flow(hass, fake_pod.url)
  assert result['errors'] == {CONF_HOST: 'unsupported_server'}


async def test_config_flow_same_host_twice(
  hass: HomeAssistant, fake_pod: FakePod
) -> None:
  """A host that is already set up is not added again."""
  MockConfigEntry(domain=DOMAIN, data={CONF_HOST: fake_pod.url}).add_to_hass(
    hass
  )
  result = await start_user_flow(hass, fake_pod.url)
  assert result['type'] is FlowResultType.ABORT
  assert result['reason'] == 'already_configured'


async def test_config_flow_strips_trailing_slash(
  hass: HomeAssistant, fake_pod: FakePod
) -> None:
  """An address entered with a trailing slash is stored without it."""
  result = await start_user_flow(hass, f' {fake_pod.url}/ ')
  assert result['type'] is FlowResultType.CREATE_ENTRY
  assert result['data'] == {CONF_HOST: fake_pod.url}


async def test_config_flow_same_host_with_trailing_slash(
  hass: HomeAssistant, fake_pod: FakePod
) -> None:
  """A trailing slash does not make a configured host look new."""
  MockConfigEntry(domain=DOMAIN, data={CONF_HOST: fake_pod.url}).add_to_hass(
    hass
  )
  result = await start_user_flow(hass, f'{fake_pod.url}/')
  assert result['type'] is FlowResultType.ABORT
  assert result['reason'] == 'already_configured'


async def test_reconfigure_to_a_host_already_set_up(
  hass: HomeAssistant, fake_pod: FakePod
) -> None:
  """Reconfigure refuses a host that another entry uses."""
  MockConfigEntry(domain=DOMAIN, data={CONF_HOST: fake_pod.url}).add_to_hass(
    hass
  )
  entry = MockConfigEntry(
    domain=DOMAIN, data={CONF_HOST: 'http://other.example'}, version=0
  )
  entry.add_to_hass(hass)

  result = await entry.start_reconfigure_flow(hass)
  result = await hass.config_entries.flow.async_configure(
    result['flow_id'], {CONF_HOST: f'{fake_pod.url}/'}
  )

  assert result['type'] is FlowResultType.ABORT
  assert result['reason'] == 'already_configured'
  assert entry.data == {CONF_HOST: 'http://other.example'}
