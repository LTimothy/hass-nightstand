"""Update platform for the Nightstand integration."""

from homeassistant.components.update import UpdateEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .constants import DOMAIN, RELEASE_TAG_URL
from .coordinator import FreeSleepCoordinator
from .pod import Pod
from .utils import latest_release


async def async_setup_entry(
  hass: HomeAssistant,
  entry: ConfigEntry,
  async_add_entities: AddEntitiesCallback,
) -> None:
  """Set up the software update entity for the Pod."""
  pod, coordinator = hass.data[DOMAIN][entry.entry_id]
  async_add_entities([SoftwareUpdate(coordinator, pod)])


class SoftwareUpdate(CoordinatorEntity[FreeSleepCoordinator], UpdateEntity):
  """Whether a newer Nightstand release is out on the Pod's channel."""

  _attr_has_entity_name = True
  _attr_name = 'Software update'
  _attr_translation_key = 'software_update'
  _attr_title = 'Nightstand'

  def __init__(self, coordinator: FreeSleepCoordinator, pod: Pod) -> None:
    """Initialize the software update entity."""
    super().__init__(coordinator)

    self.pod = pod
    self._attr_unique_id = f'{pod.id}_software_update'

  @property
  def device_info(self) -> dict:
    """Return device information for the Pod."""
    return self.pod.device_info

  @property
  def installed_version(self) -> str | None:
    """Return the Nightstand version the Pod runs."""
    return self.coordinator.data['status']['freeSleep']['version']

  @property
  def latest_version(self) -> str | None:
    """Return the newest release on the Pod's update channel."""
    releases = self.coordinator.data['releases']
    if releases is None:
      return None
    channel = self.coordinator.data['settings'].get('updateChannel', 'stable')
    return latest_release(releases, channel)

  @property
  def release_url(self) -> str | None:
    """Return the release page of the newest release."""
    latest = self.latest_version
    return f'{RELEASE_TAG_URL}{latest}' if latest else None
