"""Tests for the event stream listener and the poll fallback."""

import asyncio
import logging
from collections.abc import Callable, Generator
from datetime import timedelta
from typing import Any, Self
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from yarl import URL

from custom_components.nightstand.constants import DOMAIN
from custom_components.nightstand.coordinator import FreeSleepCoordinator
from custom_components.nightstand.websocket import PodEventListener
from tests.fake_pod import FakePod
from tests.helpers import Url

STATUS = '/api/deviceStatus'
SETTINGS = '/api/settings'
PRESENCE = '/api/metrics/presence'


async def until(predicate: Callable[[], bool]) -> None:
  """Wait until the predicate holds, for real network round trips."""
  async with asyncio.timeout(5):
    while not predicate():  # noqa: ASYNC110
      await asyncio.sleep(0.01)


def coordinator_of(hass: HomeAssistant) -> FreeSleepCoordinator:
  """Return the coordinator of the only loaded entry."""
  return next(iter(hass.data[DOMAIN].values()))[1]


async def tick(hass: HomeAssistant, fake_pod: FakePod, seconds: int) -> None:
  """Fire time forward and wait for the poll it starts to finish."""
  coordinator = coordinator_of(hass)
  polls = fake_pod.gets.count(STATUS)
  async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
  # The poll is done once it has scheduled the next one.
  await until(
    lambda: fake_pod.gets.count(STATUS) > polls
    and coordinator._unsub_refresh is not None  # noqa: SLF001
  )


async def test_status_frame_updates_climate(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
  mock_device_status: dict[str, Any],
) -> None:
  """A device-status frame updates the climate entity without a fetch."""
  hass.config.units = US_CUSTOMARY_SYSTEM
  fetches = fake_pod.gets.count(STATUS)
  await fake_pod.push(
    'device-status',
    {'left': {**mock_device_status['left'], 'targetTemperatureF': 90}},
  )
  await fake_pod.settle()

  state = hass.states.get('climate.pod_4_left_side_temperature')
  assert state is not None
  assert state.attributes['temperature'] == 90
  assert fake_pod.gets.count(STATUS) == fetches


async def test_presence_frame_updates_binary_sensor(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """A presence frame flips the presence sensor."""
  await fake_pod.push('presence', {'side': 'left', 'present': True})
  await fake_pod.settle()

  state = hass.states.get('binary_sensor.pod_4_left_side_presence')
  assert state is not None
  assert state.state == 'on'


async def test_status_poll_continues_while_connected(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """While the socket is up, each poll still fetches the device status."""
  fetches = fake_pod.gets.count(STATUS)
  settings = fake_pod.gets.count(SETTINGS)

  await tick(hass, fake_pod, 31)
  await tick(hass, fake_pod, 31)

  assert fake_pod.gets.count(SETTINGS) == settings + 2
  assert fake_pod.gets.count(STATUS) == fetches + 2


async def test_status_failure_while_connected_marks_unavailable(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """A socket with no frames does not hide a Pod that stopped answering."""
  fake_pod.errors[STATUS] = 503

  await tick(hass, fake_pod, 31)

  state = hass.states.get('climate.pod_4_left_side_temperature')
  assert state is not None
  assert state.state == 'unavailable'


async def test_frames_do_not_starve_the_poll(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """Frames every 2 s leave the 30 s poll timer alone."""
  coordinator = coordinator_of(hass)
  settings = fake_pod.gets.count(SETTINGS)

  for _ in range(2):
    timer = coordinator._unsub_refresh  # noqa: SLF001
    for _ in range(15):
      await fake_pod.push('device-status', {'wifiStrength': 80})
      await fake_pod.settle()
    # Publishing a frame must not reschedule the poll.
    assert coordinator._unsub_refresh is timer  # noqa: SLF001
    await tick(hass, fake_pod, 31)

  assert fake_pod.gets.count(SETTINGS) >= settings + 2


@pytest.mark.usefixtures('fast_reconnect')
async def test_reconnect_fetches_fresh_status(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """After a reconnect, HA shows the state the bed has now."""
  fetches = fake_pod.gets.count(STATUS)
  await fake_pod.drop()
  fake_pod.rest[STATUS]['left']['isOn'] = False
  await fake_pod.wait_connected(2)

  state = hass.states.get('climate.pod_4_left_side_temperature')
  assert state is not None
  assert state.state == 'off'
  # One fetch when the socket closes, one after the new hello.
  assert fake_pod.gets.count(STATUS) == fetches + 2
  assert fake_pod.gets[-8] == STATUS


@pytest.fixture
def slow_reconnect() -> Generator[None]:
  """Keep the listener in its first reconnect wait."""
  with patch('custom_components.nightstand.websocket.RECONNECT_MIN_S', 1000):
    yield


@pytest.mark.usefixtures('slow_reconnect')
async def test_poll_fallback_while_socket_down(
  hass: HomeAssistant, fake_pod: FakePod
) -> None:
  """Without a socket, each poll fetches the device status."""
  fake_pod.refuse_ws = True
  entry = MockConfigEntry(
    domain=DOMAIN, data={'host': fake_pod.url}, version=0, minor_version=1
  )
  entry.add_to_hass(hass)
  await hass.config_entries.async_setup(entry.entry_id)
  await hass.async_block_till_done()

  state = hass.states.get('climate.pod_4_left_side_temperature')
  assert state is not None
  assert state.state != 'unavailable'
  # Let the refresh after the refused socket finish, so a tick does not time
  # out its requests.
  coordinator = coordinator_of(hass)
  await until(
    lambda: fake_pod.gets.count(PRESENCE) >= 2
    and coordinator._unsub_refresh is not None  # noqa: SLF001
  )

  for _ in range(2):
    fetches = fake_pod.gets.count(STATUS)
    await tick(hass, fake_pod, 31)
    assert fake_pod.gets.count(STATUS) > fetches

  await hass.config_entries.async_unload(entry.entry_id)


async def test_bad_frames_are_ignored(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """Malformed frames change nothing and the listener keeps running."""

  def states() -> list[tuple[str, str, dict[str, Any]]]:
    return [
      (state.entity_id, state.state, dict(state.attributes))
      for state in hass.states.async_all()
    ]

  before = states()
  await fake_pod.push_raw('not json')
  await fake_pod.push('nope', {})
  await fake_pod.push('presence', {'side': 'middle', 'present': True})
  await fake_pod.push('presence', {'side': 'left', 'present': 'yes'})
  await fake_pod.push('device-status', None)
  await fake_pod.push_raw('[1, 2]')
  await fake_pod.settle()
  assert states() == before

  await fake_pod.push('presence', {'side': 'left', 'present': True})
  await fake_pod.settle()
  state = hass.states.get('binary_sensor.pod_4_left_side_presence')
  assert state is not None
  assert state.state == 'on'


async def test_unload_stops_listener(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,
  fake_pod: FakePod,
) -> None:
  """Unloading during the reconnect wait stops the listener for good."""
  await fake_pod.drop()
  await hass.config_entries.async_unload(pushed_integration.entry_id)
  await hass.async_block_till_done()
  async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=60))
  await asyncio.sleep(0.1)

  assert fake_pod.opened == 1
  assert pushed_integration.state is ConfigEntryState.NOT_LOADED


async def test_rest_only_setup_survives_no_socket(
  hass: HomeAssistant,
  integration: MockConfigEntry,
  http: AiohttpClientMocker,
  url: Url,
) -> None:
  """Without any socket route, setup still works and the poll runs."""
  assert integration.state is ConfigEntryState.LOADED

  def fetches() -> int:
    return sum(
      1
      for method, call_url, _data, _headers in http.mock_calls
      if method.upper() == 'GET' and call_url == URL(url(STATUS))
    )

  before = fetches()
  async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
  await until(lambda: fetches() > before)


async def test_status_frame_during_poll_survives(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """A device-status frame merged while a poll runs is not overwritten."""
  coordinator = coordinator_of(hass)
  entered = asyncio.Event()
  gate = asyncio.Event()
  fetch_settings = coordinator.api.fetch_settings

  async def held() -> dict[str, Any]:
    entered.set()
    await gate.wait()
    return await fetch_settings()

  with patch.object(coordinator.api, 'fetch_settings', held):
    task = hass.async_create_task(coordinator.async_refresh())
    await entered.wait()
    await fake_pod.push('device-status', {'wifiStrength': 1})
    await fake_pod.settle()
    gate.set()
    await task

  assert coordinator.data['status']['wifiStrength'] == 1


async def test_status_frame_during_release_fetch_survives(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """A device-status frame merged while the release list loads is kept."""
  coordinator = coordinator_of(hass)
  coordinator.releases_due_at = None
  entered = asyncio.Event()
  gate = asyncio.Event()
  fetch_releases = coordinator.api.fetch_releases

  async def held() -> list[Any]:
    entered.set()
    await gate.wait()
    return await fetch_releases()

  with patch.object(coordinator.api, 'fetch_releases', held):
    task = hass.async_create_task(coordinator.async_refresh())
    await entered.wait()
    await fake_pod.push('device-status', {'wifiStrength': 1})
    await fake_pod.settle()
    gate.set()
    await task

  assert coordinator.data['status']['wifiStrength'] == 1


async def test_presence_frame_during_release_fetch_survives(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
) -> None:
  """A presence frame merged while the release list loads is kept."""
  coordinator = coordinator_of(hass)
  coordinator.releases_due_at = None
  entered = asyncio.Event()
  gate = asyncio.Event()
  fetch_releases = coordinator.api.fetch_releases
  present = not coordinator.data['presence']['left'].get('present')

  async def held() -> list[Any]:
    entered.set()
    await gate.wait()
    return await fetch_releases()

  with patch.object(coordinator.api, 'fetch_releases', held):
    task = hass.async_create_task(coordinator.async_refresh())
    await entered.wait()
    await fake_pod.push('presence', {'side': 'left', 'present': present})
    await fake_pod.settle()
    gate.set()
    await task

  assert coordinator.data['presence']['left']['present'] is present


@pytest.fixture
def no_heartbeat() -> Generator[None]:
  """Turn off the client heartbeat."""
  # aiohttp rearms the heartbeat of a socket it closes, which fails teardown.
  with patch('custom_components.nightstand.websocket.WS_HEARTBEAT_S', None):
    yield


@pytest.mark.usefixtures('fast_reconnect', 'no_heartbeat')
async def test_failed_refresh_after_hello_retries(
  hass: HomeAssistant,
  pushed_integration: MockConfigEntry,  # noqa: ARG001
  fake_pod: FakePod,
  caplog: pytest.LogCaptureFixture,
) -> None:
  """A failed refresh after the hello reconnects instead of using stale data."""
  caplog.set_level(logging.INFO, logger='custom_components.nightstand')
  fetches = fake_pod.gets.count(SETTINGS)
  await fake_pod.drop()
  fake_pod.rest[STATUS]['left']['isOn'] = False
  settings = fake_pod.rest.pop(SETTINGS)
  # One failed refresh on the loss and one after the new hello.
  await until(
    lambda: fake_pod.opened >= 2
    and fake_pod.gets.count(SETTINGS) >= fetches + 2
  )
  await until(lambda: fake_pod.opened >= 3)
  fake_pod.rest[SETTINGS] = settings

  def left_state() -> str | None:
    state = hass.states.get('climate.pod_4_left_side_temperature')
    return state.state if state else None

  await until(lambda: left_state() == 'off' and 'is back' in caplog.text)


async def test_reconnect_backoff_doubles_to_the_cap_and_resets() -> None:
  """Retries wait 1, 2, 4 ... 30 s, and 1 s again after a good connection."""
  outcomes = [False] * 7 + [True, False]
  delays: list[float] = []

  class Stream:
    async def __aenter__(self) -> Self:
      if not outcomes.pop(0):
        raise ConnectionError('refused')
      return self

    async def __aexit__(self, *_: object) -> None:
      return None

    def __aiter__(self) -> Stream:
      return self

    async def __anext__(self) -> None:
      raise StopAsyncIteration

  async def sleep(delay: float) -> None:
    delays.append(delay)
    if not outcomes:
      raise asyncio.CancelledError

  api = MagicMock(host='http://pod')
  api.session.ws_connect = lambda *_, **__: Stream()
  coordinator = MagicMock(last_update_success=True)
  coordinator.async_refresh = AsyncMock()
  coordinator.async_request_refresh = AsyncMock()
  listener = PodEventListener(api, coordinator)

  with (
    patch('custom_components.nightstand.websocket.receive_hello', AsyncMock()),
    patch('custom_components.nightstand.websocket.asyncio.sleep', sleep),
    pytest.raises(asyncio.CancelledError),
  ):
    await listener.run()

  assert delays == [1, 2, 4, 8, 16, 30, 30, 1, 2]
