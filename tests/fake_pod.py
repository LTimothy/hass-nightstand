"""A local fake Nightstand server for integration tests."""

import asyncio
import json
from typing import Any

from aiohttp import WSMsgType, web

from tests.helpers import Json

DEFAULT_HELLO: dict[str, Any] = {
  'ts': '2026-11-27T00:00:00.000Z',
  'server': 'nightstand',
  'version': '3.12.0',
}

WAIT_TIMEOUT_S = 5


class FakePod:
  """Serves the REST routes and the `/ws/events` stream of a Pod."""

  url: str

  def __init__(self, rest: dict[str, Any]) -> None:
    """Initialize the fake Pod with GET path to JSON body mappings."""
    self.rest = rest
    self.errors: dict[str, int] = {}
    self.gets: list[str] = []
    self.posts: list[tuple[str, Any]] = []
    self.hello: dict[str, Any] | None = dict(DEFAULT_HELLO)
    self.refuse_ws = False
    self.ringing: set[str] = set()
    self.app = web.Application()
    self.app.router.add_get('/ws/events', self._events)
    self.app.router.add_get('/{tail:.*}', self._get)
    self.app.router.add_post('/api/alarm/snooze', self._snooze)
    self.app.router.add_post('/{tail:.*}', self._post)
    self.app.on_shutdown.append(self._shutdown)
    self._sockets: list[web.WebSocketResponse] = []
    self._pongs: dict[int, asyncio.Event] = {}
    self.opened = 0
    self._changed = asyncio.Event()

  async def _get(self, request: web.Request) -> web.StreamResponse:
    self.gets.append(request.path)
    if request.path in self.errors:
      return web.Response(status=self.errors[request.path])
    if request.path not in self.rest:
      raise web.HTTPNotFound
    return web.json_response(self.rest[request.path])

  async def _post(self, request: web.Request) -> web.StreamResponse:
    self.posts.append((request.path, await request.json()))
    return web.Response(status=204)

  async def _snooze(self, request: web.Request) -> web.StreamResponse:
    body = await request.json()
    self.posts.append((request.path, body))
    if not isinstance(body, dict) or set(body) != {'side'}:
      return web.json_response({'error': 'Invalid request data'}, status=400)
    if body['side'] not in self.ringing:
      return web.json_response(
        {'error': 'No alarm is ringing on this side'}, status=409
      )
    return web.json_response({'snoozedUntil': '2026-11-27T15:05:00.000Z'})

  async def _events(self, request: web.Request) -> web.StreamResponse:
    if self.refuse_ws:
      raise web.HTTPNotFound
    ws = web.WebSocketResponse(autoping=False)
    await ws.prepare(request)
    self._sockets.append(ws)
    self._pongs[id(ws)] = asyncio.Event()
    self.opened += 1
    self._changed.set()
    if self.hello is not None:
      await ws.send_json({'channel': 'hello', 'payload': self.hello})
    try:
      async for msg in ws:
        if msg.type is WSMsgType.PING:
          await ws.pong(msg.data)
        elif msg.type is WSMsgType.PONG:
          self._pongs[id(ws)].set()
    finally:
      self._sockets.remove(ws)
      self._pongs.pop(id(ws))
      self._changed.set()
    return ws

  async def _shutdown(self, _app: web.Application) -> None:
    await self.drop()

  async def push(self, channel: str, payload: Json) -> None:
    """Send one envelope to every open socket."""
    await self.push_raw(json.dumps({'channel': channel, 'payload': payload}))

  async def push_raw(self, text: str) -> None:
    """Send raw text to every open socket."""
    for ws in list(self._sockets):
      await ws.send_str(text)

  async def drop(self) -> None:
    """Close every open socket."""
    for ws in list(self._sockets):
      await ws.close()

  async def settle(self) -> None:
    """Wait until every open client has read everything sent before."""
    # The client answers a ping only once it reads past the earlier frames.
    async with asyncio.timeout(WAIT_TIMEOUT_S):
      for ws in list(self._sockets):
        event = self._pongs[id(ws)]
        event.clear()
        await ws.ping()
        await event.wait()

  async def wait_connected(self, count: int = 1) -> None:
    """Wait until the nth socket has opened and its client is reading."""
    async with asyncio.timeout(WAIT_TIMEOUT_S):
      while self.opened < count:
        self._changed.clear()
        await self._changed.wait()
    await self.settle()
