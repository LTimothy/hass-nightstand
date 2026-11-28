"""Tests for the local fake Pod used by the integration tests."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from tests.fake_pod import FakePod


async def test_fake_pod_serves_rest_and_frames(
  hass: HomeAssistant, fake_pod: FakePod
) -> None:
  """The fake Pod answers REST calls and pushes frames over the socket."""
  session = async_get_clientsession(hass)
  async with session.get(f'{fake_pod.url}/api/deviceStatus') as response:
    assert (await response.json())['hubVersion'] == 'Pod 4'
  async with session.ws_connect(f'{fake_pod.url}/ws/events') as ws:
    assert (await ws.receive_json())['payload']['server'] == 'nightstand'
    await fake_pod.push('tap', {'side': 'left', 'gesture': 'doubleTap'})
    assert (await ws.receive_json()) == {
      'channel': 'tap',
      'payload': {'side': 'left', 'gesture': 'doubleTap'},
    }
  assert fake_pod.gets == ['/api/deviceStatus']
