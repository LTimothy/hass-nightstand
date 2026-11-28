"""Listener for the Nightstand event stream at `/ws/events`."""

import asyncio
import json

from aiohttp import WSMsgType

from .api import FreeSleepAPI, receive_hello, ws_url
from .constants import RECONNECT_MAX_S, RECONNECT_MIN_S, WS_HEARTBEAT_S
from .coordinator import FreeSleepCoordinator
from .logger import log


class PodEventListener:
  """Keeps the event stream open and feeds its frames to the coordinator."""

  def __init__(
    self,
    api: FreeSleepAPI,
    coordinator: FreeSleepCoordinator,
  ) -> None:
    """
    Initialize the listener.

    :param api: The API client whose host and session are used.
    :param coordinator: The coordinator that receives the frames.
    """
    self.api = api
    self.coordinator = coordinator

  async def _refresh(self) -> None:
    """Fetch the state once, since the server sends no snapshot."""
    await self.coordinator.async_refresh()
    if not self.coordinator.last_update_success:
      raise ConnectionError('refresh_failed')

  async def run(self) -> None:
    """Connect, read frames and reconnect with backoff until cancelled."""
    delay = RECONNECT_MIN_S
    lost = False

    while True:
      try:
        async with self.api.session.ws_connect(
          ws_url(self.api.host), heartbeat=WS_HEARTBEAT_S
        ) as ws:
          await receive_hello(ws)
          await self._refresh()
          self.coordinator.ws_connected = True
          delay = RECONNECT_MIN_S
          if lost:
            log.info(f'Event stream to "{self.api.host}" is back.')
            lost = False

          async for msg in ws:
            if msg.type is not WSMsgType.TEXT:
              continue
            try:
              envelope = json.loads(msg.data)
            except ValueError:
              continue
            self.coordinator.handle_frame(envelope)
      except Exception as error:  # noqa: BLE001
        log.debug(f'Event stream to "{self.api.host}" failed: {error}')

      if self.coordinator.ws_connected and not lost:
        log.warning(
          f'Event stream to "{self.api.host}" was lost, polling until it '
          'returns.'
        )
        lost = True
      self.coordinator.ws_connected = False
      await self.coordinator.async_request_refresh()
      await asyncio.sleep(delay)
      delay = min(delay * 2, RECONNECT_MAX_S)
