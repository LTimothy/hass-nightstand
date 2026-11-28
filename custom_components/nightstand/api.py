"""
Client for interacting with Free Sleep devices over the HTTP API.

This module provides the `FreeSleepAPI` class, which allows fetching device
status and settings, as well as updating device configurations.
"""

from asyncio import Lock, timeout
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from aiohttp import ClientResponse, ClientResponseError, ClientSession
from yarl import URL

from .constants import (
  ALARM_SNOOZE_ENDPOINT,
  DEVICE_STATUS_ENDPOINT,
  EVENTS_ENDPOINT,
  HELLO_TIMEOUT_S,
  JOBS_ENDPOINT,
  MISSED_ALARMS_ENDPOINT,
  NEXT_ALARM_ENDPOINT,
  PRESENCE_ENDPOINT,
  RELEASES_URL,
  RHYTHM_SLEEPS_ENDPOINT,
  SERVICES_ENDPOINT,
  SETTINGS_ENDPOINT,
  SLEEP_ENDPOINT,
  SLEEP_LOOKBACK_H,
  SLEEP_SCORE_ENDPOINT,
  VITALS_SUMMARY_ENDPOINT,
  PodSide,
)
from .logger import log


def ws_url(host: str) -> str:
  """Return the event stream URL for a host URL."""
  url = URL(host)
  scheme = 'wss' if url.scheme == 'https' else 'ws'
  return str(
    url.with_scheme(scheme).with_path(url.path.rstrip('/') + EVENTS_ENDPOINT)
  )


class FreeSleepAPI:
  """An API client to interact with Free Sleep devices."""

  host: str
  session: ClientSession
  _lock: Lock

  def __init__(self, host: str, session: ClientSession) -> None:
    """
    Initialize the Free Sleep API client.

    :param host: The host URL of the Free Sleep device.
    :param session: The `aiohttp` ClientSession to use for HTTP requests.
    """
    log.debug(f'Initializing Free Sleep API with host "{host}".')

    self.host = host
    self.session = session
    self._lock = Lock()

  async def parse_response(self, response: ClientResponse) -> dict[str, Any]:
    """
    Parse the JSON response from the Free Sleep device.

    This handles the case where the response status is 204 (No Content), and
    returns an empty dictionary in that case.

    :param response: The HTTP response object.
    :return: A dictionary containing the parsed JSON data.
    """
    if response.status == 204:
      log.debug('-> No content')
      return {}

    data = await response.json(content_type=None)
    log.debug(f'-> {data}')
    return data

  async def error_message(self, response: ClientResponse) -> str | None:
    """
    Return the `error` field of an error response, if it has one.

    :param response: The HTTP response object.
    """
    try:
      body = await response.json(content_type=None)
    except ValueError:
      return None
    return (
      str(body['error']) if isinstance(body, dict) and 'error' in body else None
    )

  async def get(
    self, url: str, params: Mapping[str, str] | None = None
  ) -> dict[str, Any]:
    """
    Send a GET request to the specified URL and return the JSON response.

    :param url: The URL to send the GET request to.
    :param params: Optional query parameters to include in the GET request.
    :return: A dictionary containing the JSON response.
    """
    async with self._lock:
      log.debug(f'GET {url}')
      async with self.session.get(url, params=params, timeout=10) as response:
        response.raise_for_status()
        return await self.parse_response(response)

  async def post(
    self, url: str, json_data: dict[str, Any] | list[Any]
  ) -> dict[str, Any]:
    """
    Send a POST request to the specified URL with JSON data and return the JSON
    response.

    :param url: The URL to send the POST request to.
    :param json_data: The JSON data to include in the POST request.
    :return: A dictionary containing the JSON response, if any.
    """
    async with self._lock:
      log.debug(f'POST {url} with data "{json_data}".')
      async with self.session.post(url, json=json_data, timeout=10) as response:
        try:
          response.raise_for_status()
        except ClientResponseError as error:
          # The server says why it refused, for example an away side.
          if response.status in (400, 409):
            error.message = await self.error_message(response) or error.message
          raise
        return await self.parse_response(response)

  async def fetch_device_status(self) -> dict[str, Any]:
    """
    Fetch the current status from the Free Sleep device.

    :return: A dictionary containing the device status.
    """
    url = f'{self.host}{DEVICE_STATUS_ENDPOINT}'
    log.debug(f'Fetching device status from device at "{url}".')

    return await self.get(url)

  async def fetch_settings(self) -> dict[str, Any]:
    """
    Fetch the current settings from the Free Sleep device.

    :return: A dictionary containing the device settings.
    """
    url = f'{self.host}{SETTINGS_ENDPOINT}'
    log.debug(f'Fetching settings from device at "{url}".')

    return await self.get(url)

  async def fetch_services(self) -> dict[str, Any]:
    """
    Fetch the services from the Free Sleep device.

    :return: A dictionary containing the services.
    """
    url = f'{self.host}{SERVICES_ENDPOINT}'
    log.debug(f'Fetching services from device at "{url}".')

    return await self.get(url)

  async def fetch_vitals(self, side: PodSide) -> dict[str, Any]:
    """
    Fetch the current vitals for a specific side of the Free Sleep device.

    :param side: The side of the pod ("left" or "right").
    :return: A dictionary containing the side vitals.
    """
    url = f'{self.host}{VITALS_SUMMARY_ENDPOINT}'
    log.debug(f'Fetching vitals for side "{side}" from device at "{url}".')

    start_time = datetime.now(UTC) - timedelta(minutes=5)
    return await self.get(
      url,
      params={
        'side': side,
        'startTime': start_time.strftime('%Y-%m-%dT%H:%M:%SZ'),
      },
    )

  async def fetch_presence(self) -> dict[str, Any]:
    """
    Fetch the current presence data for both sides of the Free Sleep device.

    :return: A dictionary containing presence data for left and right sides.
    """
    url = f'{self.host}{PRESENCE_ENDPOINT}'
    log.debug(f'Fetching presence data from device at "{url}".')

    return await self.get(url)

  async def fetch_sleeps(
    self, side: PodSide, start: datetime, end: datetime
  ) -> list[dict[str, Any]]:
    """
    Fetch the scheduled sleeps of a side that overlap a window.

    :param side: The side of the pod ("left" or "right").
    :param start: The start of the window.
    :param end: The end of the window.
    :return: The sleeps, from Rhythms or the weekly schedule.
    """
    return cast(
      'list[dict[str, Any]]',
      await self.get(
        f'{self.host}{RHYTHM_SLEEPS_ENDPOINT}',
        params={
          'side': side,
          'from': start.isoformat(timespec='seconds'),
          'to': end.isoformat(timespec='seconds'),
        },
      ),
    )

  async def fetch_next_alarm(self) -> dict[str, Any] | None:
    """
    Fetch the next scheduled alarm for each side.

    :return: The alarm for each side, or None if the server has no route.
    """
    try:
      return await self.get(f'{self.host}{NEXT_ALARM_ENDPOINT}')
    except ClientResponseError as error:
      # Servers before the route answer 404.
      if error.status == 404:
        return None
      raise

  async def fetch_missed_alarms(self) -> list[dict[str, Any]]:
    """
    Fetch the alarms of the last 7 days that were due but did not ring.

    :return: The missed alarms of both sides.
    """
    body = await self.get(f'{self.host}{MISSED_ALARMS_ENDPOINT}')
    return body['missed']

  async def fetch_sleep_score(
    self, side: PodSide
  ) -> tuple[dict[str, Any] | None, int | None]:
    """
    Fetch the newest sleep record for a side and its score.

    :param side: The side of the pod ("left" or "right").
    :return: The record, or None with no recent record, and the score, or
      None without a record or with the score off.
    """
    start = datetime.now(UTC) - timedelta(hours=SLEEP_LOOKBACK_H)
    records = cast(
      'list[dict[str, Any]]',
      await self.get(
        f'{self.host}{SLEEP_ENDPOINT}',
        params={
          'side': side,
          'startTime': start.strftime('%Y-%m-%dT%H:%M:%SZ'),
        },
      ),
    )
    if not records:
      return None, None

    # Records come oldest first.
    night = records[-1]
    score = await self.get(
      f'{self.host}{SLEEP_SCORE_ENDPOINT}',
      params={
        'side': side,
        'startTime': night['entered_bed_at'],
        'endTime': night['left_bed_at'],
      },
    )
    return night, score['score'] if score.get('active') else None

  async def fetch_releases(self) -> list[Any]:
    """
    Fetch the Nightstand release list from GitHub.

    :return: The `releases` entries of releases.json.
    :raises TypeError: If the body has no release list.
    """
    # Not under the lock, since this does not talk to the Pod.
    async with self.session.get(RELEASES_URL, timeout=10) as response:
      response.raise_for_status()
      body = await response.json(content_type=None)
    releases = body.get('releases') if isinstance(body, dict) else None
    if not isinstance(releases, list):
      raise TypeError('no_releases')
    return releases

  async def fetch_hello(self) -> dict[str, Any]:
    """
    Open the event stream and return the payload of its hello frame.

    :return: The hello payload, which identifies the server.
    :raises ValueError: `cannot_connect` if no hello frame arrives.
    """
    url = ws_url(self.host)
    log.debug(f'Fetching hello frame from "{url}".')

    try:
      async with (
        timeout(HELLO_TIMEOUT_S),
        self.session.ws_connect(url) as ws,
      ):
        envelope = await ws.receive_json()
    except Exception as error:
      raise ValueError('cannot_connect') from error

    if (
      not isinstance(envelope, dict)
      or envelope.get('channel') != 'hello'
      or not isinstance(envelope.get('payload'), dict)
    ):
      raise ValueError('cannot_connect')

    return envelope['payload']

  async def update_device_status(self, json_data: dict[str, Any]) -> None:
    """
    Update the device status on the Free Sleep device.

    :param json_data: The JSON data to send in the update.
    """
    url = f'{self.host}{DEVICE_STATUS_ENDPOINT}'
    log.debug(
      f'Updating device status on device at "{url}" with data "{json_data}".'
    )

    await self.post(url, json_data)

  async def update_settings(self, json_data: dict[str, Any]) -> None:
    """
    Update the device settings on the Free Sleep device.

    :param json_data: The JSON data to send in the update.
    """
    url = f'{self.host}{SETTINGS_ENDPOINT}'
    log.debug(
      f'Updating settings on device at "{url}" with data "{json_data}".'
    )

    await self.post(url, json_data)

  async def update_services(self, json_data: dict[str, Any]) -> None:
    """
    Update the services on the Free Sleep device.

    :param json_data: The JSON data representing the new services.
    """
    url = f'{self.host}{SERVICES_ENDPOINT}'
    log.debug(
      f'Updating services on device at "{url}" with data "{json_data}".'
    )

    await self.post(url, json_data)

  async def snooze_alarm(self, side: PodSide) -> None:
    """
    Snooze the ringing alarm on a side.

    :param side: The side of the pod ("left" or "right").
    """
    await self.post(f'{self.host}{ALARM_SNOOZE_ENDPOINT}', {'side': side})

  async def run_jobs(self, jobs: list[str]) -> None:
    """
    Run specified jobs on the Free Sleep device.

    :param jobs: A list of job names to run.
    """
    url = f'{self.host}{JOBS_ENDPOINT}'
    log.debug(f'Running jobs on device at "{url}" with data "{jobs}".')

    await self.post(url, jobs)
