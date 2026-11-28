"""Tests for the Free Sleep integration's `__init__.py` module."""

import asyncio
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from pytest_homeassistant.common import MockConfigEntry
from syrupy import SnapshotAssertion

from custom_components.nightstand import DOMAIN, async_setup_entry
from tests.fake_pod import FakePod
from tests.helpers import Url


async def test_async_setup_entry(
  hass: HomeAssistant,
  url: Url,
  mock_coordinator_data: dict[str, Any],
) -> None:
  """Test the `async_setup_entry` function for setting up a config entry."""
  entry = MockConfigEntry(
    domain=DOMAIN,
    data={
      'host': url(),
    },
    entry_id='test-entry-id',
  )
  entry.add_to_hass(hass)

  def refresh(coordinator: DataUpdateCoordinator) -> None:
    coordinator.data = mock_coordinator_data

  with (
    patch(
      'custom_components.nightstand.FreeSleepCoordinator.async_config_entry_first_refresh',
      autospec=True,
      side_effect=refresh,
    ),
    patch(
      'homeassistant.config_entries.ConfigEntries.async_forward_entry_setups'
    ),
    patch(
      'custom_components.nightstand.PodEventListener.run', new=AsyncMock()
    ) as run,
  ):
    assert await async_setup_entry(hass, entry)
    await hass.async_block_till_done()

  run.assert_awaited_once()
  assert hass.data[DOMAIN]
  assert hass.data[DOMAIN][entry.entry_id]


async def test_device_registry_snapshot(
  hass: HomeAssistant, integration: MockConfigEntry, snapshot: SnapshotAssertion
) -> None:
  """
  Test that the device registry contains the expected devices for the
  Free Sleep integration.
  """
  registry = device_registry.async_get(hass)

  devices = sorted(
    [
      {
        'name': device.name,
        'manufacturer': device.manufacturer,
        'model': device.model,
        'configuration_url': device.configuration_url,
        'identifiers': sorted(device.identifiers),
        'via_device': via.name
        if device.via_device_id
        and (via := registry.async_get(device.via_device_id))
        else None,
      }
      for device in device_registry.async_entries_for_config_entry(
        registry, integration.entry_id
      )
    ],
    key=lambda entry: entry['name'] or '',
  )

  assert devices == snapshot


async def test_no_services_registered(
  hass: HomeAssistant,
  integration: MockConfigEntry,  # noqa: ARG001
) -> None:
  """The integration registers no services of its own."""
  assert hass.services.async_services().get(DOMAIN) is None


async def test_write_waits_for_poll_get(
  hass: HomeAssistant, pushed_integration: MockConfigEntry, fake_pod: FakePod
) -> None:
  """A write queues behind a poll request that is in flight."""
  pod, coordinator = hass.data[DOMAIN][pushed_integration.entry_id]
  posts = len(fake_pod.posts)

  # Holding the lock stands in for a poll GET in flight.
  async with coordinator.api._lock:  # noqa: SLF001
    write = hass.async_create_task(pod.set_reboot_daily(False))
    await asyncio.sleep(0.1)
    assert len(fake_pod.posts) == posts

  await write
  assert len(fake_pod.posts) == posts + 1
